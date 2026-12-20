"""One command surface for humans, agents and unattended jobs."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from zipfile import BadZipFile

import click
from yaml import YAMLError

from . import (
    Profile,
    audit,
    compile_source,
    demo,
    edit,
    extract,
    finalize,
    format_doc,
    inspect,
    plan,
    reference,
)

source = click.Path(exists=True, dir_okay=False, path_type=Path)
target = click.Path(path_type=Path)
policy = click.option("--profile", "-p", type=source, required=True, help="YAML or JSON policy")
dest = click.option("--out", "-o", type=target, required=True, help="New output path")


def emit(value, *, error=False):
    # Windows pipes can use a legacy code page even when the terminal supports Unicode.
    stream = sys.stderr if error else sys.stdout
    escape = (stream.encoding or "").lower() not in {"utf-8", "utf8"}
    click.echo(
        json.dumps(value, ensure_ascii=escape, default=str, indent=None if error else 2), err=error
    )


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(package_name="docxfoundry")
def cli():
    """Inspect, typeset and verify Word documents. Outputs are always new files."""


@cli.command("doctor")
def doctor_cmd():
    """List installed tools without starting a Word session."""
    from importlib.util import find_spec

    emit(
        dict(
            python=sys.version.split()[0],
            platform=sys.platform,
            quarto=shutil.which("quarto"),
            pandoc=shutil.which("pandoc"),
            com_bridge=bool(find_spec("win32com")),
            mcp=bool(find_spec("mcp")),
            desktop=bool(find_spec("tkinter")),
        )
    )


@cli.command("demo")
@click.argument("folder", type=target)
def demo_cmd(folder):
    """Create a four-page synthetic sample and an editable YAML profile."""
    demo(folder)
    emit({"created": folder})


@cli.command("inspect")
@click.argument("document", type=source)
def inspect_cmd(document):
    """Inventory editable objects, sections, heading paths and rule candidates."""
    emit(inspect(document))


@cli.command("extract")
@click.argument("document", type=source)
@dest
def extract_cmd(document, out):
    """Extract observed properties. Confirm against the written specification."""
    extract(document).dump(out)
    emit({"profile": out, "review_required": True})


@cli.command("schema")
def schema():
    """Emit the versioned profile JSON schema."""
    emit(Profile.model_json_schema())


@cli.command("plan")
@click.argument("document", type=source)
@policy
def plan_cmd(document, profile):
    """Preview the exact scopes and properties proposed for change."""
    emit(plan(document, Profile.load(profile)))


@cli.command("apply")
@click.argument("document", type=source)
@policy
@dest
@click.option("--expect", help="Require the revision returned by plan.")
def apply_cmd(document, profile, out, expect):
    """Apply confirmed layout rules without rewriting the body."""
    emit(format_doc(document, Profile.load(profile), out, expect))


@cli.command("edit")
@click.argument("document", type=source)
@click.option("--old", required=True, help="Unique phrase in one plain text run.")
@click.option("--new", required=True)
@click.option("--author", help="Record a native tracked change with this author.")
@click.option("--expect", help="Require a specific revision.")
@dest
def edit_cmd(document, old, new, author, expect, out):
    """Replace one unambiguous body phrase, optionally as a Word revision."""
    edit(document, out, old, new, author, expect)
    emit({"document": out, "tracked": bool(author)})


@cli.command("reference")
@policy
@click.option("--template", type=source)
@dest
def reference_cmd(profile, template, out):
    """Create a DOCX reference file for Pandoc or Quarto."""
    reference(Profile.load(profile), out, template)
    emit({"reference": out})


@cli.command("compile")
@click.argument("file", type=source)
@click.option("--reference-doc", type=source)
@dest
def compile_cmd(file, reference_doc, out):
    """Compile trusted Markdown or Quarto with an optional reference DOCX."""
    compile_source(file, out, reference_doc)
    emit({"document": out})


def check_pdf(pdf, profile, html, summary):
    report = audit(pdf, profile, images=bool(html))
    if html:
        from .review import save

        save(report, html)
        for page in report["pages"]:
            page.pop("thumbnail", None)
    if summary:
        report["page_count"] = len(report.pop("pages"))
    emit(report)
    if report["status"] != "pass":
        raise click.exceptions.Exit(2)


@cli.command("audit")
@click.argument("pdf", type=source)
@policy
@click.option("--html", type=target, help="Self-contained report including page images.")
@click.option("--summary", is_flag=True, help="Only return exceptions and totals.")
def audit_cmd(pdf, profile, html, summary):
    """Measure actual PDF coordinates, headers and visible folios. Issues exit 2."""
    check_pdf(pdf, Profile.load(profile), html, summary)


@cli.command("publish")
@click.argument("document", type=source)
@click.option("--insert", type=source, help="Trusted document to insert at a bookmark.")
@click.option("--bookmark")
@click.option("--profile", "-p", type=source, help="Audit after Word export. Does not auto-apply.")
@dest
def publish_cmd(document, insert, bookmark, profile, out):
    """Refresh fields, save, reopen and export via desktop Word (trusted input)."""
    rules = Profile.load(profile) if profile else None
    pdf = finalize(document, out, insert=insert, bookmark=bookmark)
    if rules:
        check_pdf(pdf, rules, out / "review.html", True)
    else:
        emit({"document": out / "document.docx", "pdf": pdf})


@cli.command("desktop")
def desktop_cmd():
    """Open the local desktop workbench."""
    from .desktop import launch

    launch()


@cli.command("mcp")
@click.option("--root", type=click.Path(file_okay=False, exists=True, path_type=Path), required=True)
def mcp_cmd(root):
    """Run a workspace-scoped MCP server over stdio. Install the agent extra."""
    from .agent import serve

    serve(root)


def main():
    try:
        code = cli(standalone_mode=False)
        if isinstance(code, int):
            sys.exit(code)
    except click.ClickException as exc:
        exc.show()
        sys.exit(exc.exit_code)
    except (
        OSError,
        ValueError,
        RuntimeError,
        BadZipFile,
        KeyError,
        YAMLError,
        SyntaxError,
        ImportError,
        subprocess.CalledProcessError,
    ) as exc:
        emit({"error": type(exc).__name__, "detail": str(exc)}, error=True)
        sys.exit(1)
