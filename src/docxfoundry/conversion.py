"""Explicit conversion engines. Layout preservation and semantic reflow have different contracts."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pypdfium2 as pdfium

from .document import load_doc, objects, revision
from .engine import compile_source, finalize, output
from .pages import PDF_LOCK
from .pdf_import import import_pdf
from .tools import pandoc, require, tool

ROUTES = {
    "word": (".docx", ".pdf"),
    "office": (".docx", ".pdf"),
    "latex": (".docx", ".pdf"),
    "layout": (".pdf", ".docx"),
    "reflow": (".pdf", ".docx"),
    "text": (".pdf", ".docx"),
    "facsimile": (".pdf", ".docx"),
    "ocr": (".pdf", ".docx"),
    "markdown": (".docx", ".md"),
    "compose": (".md", ".docx"),
}
CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\u3040-\u30ff\uac00-\ud7af]")


def capabilities():
    return {
        "platform": sys.platform,
        "tools": {
            n: tool(n)
            for n in ("pandoc", "quarto", "xelatex", "tectonic", "soffice", "tesseract", "pdf2docx")
        },
        "routes": {name: dict(source=a, target=b) for name, (a, b) in ROUTES.items()},
    }


def _run(args, work, env=None):
    proc = subprocess.run(args, cwd=work, capture_output=True, env=env)
    diagnostic = proc.stderr.decode("utf-8", errors="replace").strip()
    if proc.returncode:
        raise RuntimeError(diagnostic or proc.stdout.decode(errors="replace") or f"{args[0]} failed")
    return diagnostic.splitlines()


def _typeset(src: Path, tmp: Path, font: str | None, tex: str, toc: bool):
    with ZipFile(src) as archive:
        cjk = any(
            CJK.search(archive.read(n).decode("utf-8-sig"))
            for n in ("word/document.xml", "word/footnotes.xml", "word/endnotes.xml")
            if n in archive.namelist()
        )
    if font and re.search(r"[^\w .-]", font):
        raise ValueError("Use a font family name")
    compiler = require(tex)
    engine_dir = str(Path(compiler).parent)
    env = dict(os.environ, PATH=engine_dir + os.pathsep + os.environ.get("PATH", ""))
    header = tmp.parent / "layout.tex"
    header.write_text(
        r"""
\setlength{\emergencystretch}{2em}
\setlength{\parindent}{1.5em}
\setlength{\parskip}{0.22em plus 0.05em}
\renewcommand{\arraystretch}{1.18}
\setlength{\abovecaptionskip}{8pt}
\setlength{\belowcaptionskip}{5pt}
\clubpenalty=10000
\widowpenalty=10000
\displaywidowpenalty=10000
\raggedbottom
"""
        + (
            r"""
\setlength{\parindent}{2em}
\renewcommand{\figurename}{图}
\renewcommand{\tablename}{表}
\renewcommand{\contentsname}{目录}
\usepackage{xeCJKfntef}
\xeCJKDeclareCharClass{CJK}{"2160 -> "2188, "2460 -> "24FF}
\AtBeginDocument{\let\ul\CJKunderline}
"""
            if cjk
            else ""
        ),
        encoding="utf8",
    )
    args = [
        *pandoc(),
        "--from=docx",
        "--to=latex",
        "--standalone",
        "--sandbox",
        "--pdf-engine=" + tex,
        "--include-in-header=" + str(header),
        "-V",
        "papersize=a4",
        "-V",
        "fontsize=11pt",
        "-V",
        "linestretch=1.18",
        "-V",
        "geometry:top=26mm,bottom=27mm,left=25mm,right=25mm",
        "-V",
        "colorlinks=true",
        "-V",
        "linkcolor=black",
        "-V",
        "urlcolor=teal",
        "-V",
        "citecolor=black",
    ]
    if tex == "xelatex":
        args.append("--pdf-engine-opt=-no-shell-escape")
    if sys.platform == "win32":
        args += ["-V", "mainfont=Times New Roman"]
    if toc:
        args.append("--toc")
    if cjk:
        family = font or (
            "SimSun"
            if sys.platform == "win32"
            else "Songti SC"
            if sys.platform == "darwin"
            else "Noto Serif CJK SC"
        )
        args += ["-V", "CJKmainfont=" + family, "-V", "CJKoptions=AutoFakeBold=2.2"]
    warnings = _run([*args, str(src), "-o", str(tmp)], tmp.parent, env)
    missing = [x for x in warnings if "Missing character:" in x]
    if missing:
        raise ValueError(f"Missing glyphs in output. {sorted(set(missing))}")
    return dict(compiler=tex, warnings=warnings, layout="retypeset", cjk=cjk)


def _export(src, tmp, mode, font, tex, toc):
    if mode == "latex":
        return _typeset(src, tmp, font, tex, toc)
    if mode == "word":
        pdf = finalize(src, tmp.parent / "word")
    else:
        load_doc(src)
        profile = (tmp.parent / "office-user").as_uri()
        _run(
            [
                require("soffice"),
                "-env:UserInstallation=" + profile,
                "--headless",
                "--convert-to",
                "pdf:writer_pdf_Export",
                "--outdir",
                str(tmp.parent),
                str(src),
            ],
            tmp.parent,
        )
        pdf = tmp.parent / (src.stem + ".pdf")
    if pdf != tmp:
        shutil.move(pdf, tmp)
    return dict(layout="native")


def convert(
    source: Path,
    dest: Path,
    mode: str,
    *,
    dpi: int = 200,
    language: str = "eng",
    font: str | None = None,
    tex: str = "xelatex",
    toc: bool = False,
    expected: str | None = None,
) -> dict:
    src = source.resolve(strict=True)
    if mode not in ROUTES or ROUTES[mode] != (src.suffix.lower(), dest.suffix.lower()):
        raise ValueError(f"Choose a matching conversion from {ROUTES}")
    if dpi <= 0 or tex not in ("xelatex", "tectonic"):
        raise ValueError("Use a positive dpi and a supported LaTeX engine")
    if mode in {"word", "reflow"} and sys.platform != "win32":
        raise RuntimeError("This conversion needs desktop Word on Windows")
    if mode == "ocr" and not re.fullmatch(r"[\w+.-]+", language):
        raise ValueError("Specify installed Tesseract languages such as chi_sim+eng")
    version = revision(src)
    if expected is not None and expected != version:
        raise ValueError("Stale source revision")
    result: dict[str, object] = dict(mode=mode, source_revision=version, document=str(dest))
    with output(dest.absolute(), dest.suffix.lower()) as tmp:
        if dest.suffix.lower() == ".pdf":
            result.update(_export(src, tmp, mode, font, tex, toc))
            with PDF_LOCK, pdfium.PdfDocument(tmp) as pdf:
                result["pages"] = len(pdf)
        elif mode == "markdown":
            result["warnings"] = _run(
                [
                    *pandoc(),
                    "--sandbox",
                    "-f",
                    "docx",
                    "-t",
                    "gfm",
                    "--wrap=none",
                    "--embed-resources",
                    "--standalone",
                    str(src),
                    "-o",
                    str(tmp),
                ],
                tmp.parent,
            )
        else:
            if mode == "compose":
                compile_source(src, tmp)
            elif mode == "layout":
                _run([require("pdf2docx"), "convert", str(src), "--docx_file=" + str(tmp)], tmp.parent)
            elif mode == "reflow":
                from .native import reflow_pdf

                reflow_pdf(src, tmp)
            else:
                result.update(import_pdf(src, tmp, mode, dpi, language))
            doc = load_doc(tmp)
            result["objects"] = objects(doc)
            result["paragraphs"] = len(doc.paragraphs)
        if revision(src) != version:
            raise ValueError("Source changed during conversion")
    result["revision"] = revision(dest)
    return result
