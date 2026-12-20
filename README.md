<p align="center"><img src="docs/art/cover.svg" alt="DocxFoundry — editable Word documents and layout review" width="100%"></p>

<p align="center">
  <a href="README.md"><b>English</b></a>　·　<a href="README.zh-CN.md"><b>简体中文</b></a>
</p>

<p align="center">
  <a href="https://github.com/Xalzeroph/DocxFoundry/actions/workflows/ci.yml"><img alt="Build and verify" src="https://github.com/Xalzeroph/DocxFoundry/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="pyproject.toml"><img alt="Python 3.12 to 3.14" src="https://img.shields.io/badge/Python-3.12%E2%80%933.14-285981?logo=python&amp;logoColor=white"></a>
  <a href="uv.lock"><img alt="uv lock" src="https://img.shields.io/badge/uv-locked-513d77?logo=uv&amp;logoColor=white"></a>
  <a href="docs/agents.md"><img alt="MCP stdio" src="https://img.shields.io/badge/MCP-stdio-096b66?logo=modelcontextprotocol&amp;logoColor=white"></a>
  <a href="docs/conversion.md"><img alt="LaTeX" src="https://img.shields.io/badge/LaTeX-XeTeX-205451?logo=latex&amp;logoColor=white"></a>
</p>

<p align="center"><strong>Style a manuscript, review native Word changes and check the exported page.</strong><br>
Word 排版、原生修订、LaTeX 重排与逐页复核</p>

<p align="center"><a href="docs/conversion.md">Conversion guide</a> · <a href="docs/agents.md">Agent setup</a> · <a href="docs/policy.md">Profile reference</a> · <a href="examples/sampling.pdf">Sample PDF</a></p>

## <img src="docs/art/page.svg" width="22" alt=""> See where a page moved

A report had a 10 mm gutter in every section. Even pages still began 10 mm too far left. After fixing the gutter, the wrong running head appeared on 15 pages. DocxFoundry checks each rule in the final PDF, with measured positions and an offline page viewer.

[![Two pages aligned to a 35 mm guide in the Chinese desktop workflow](docs/preview.png)](docs/preview.png)

## <img src="docs/art/start.svg" width="22" alt=""> Run the four-page demo

Install [uv](https://docs.astral.sh/uv/), clone this repository and run these commands from the checkout. On Windows you can also double-click [start.cmd](start.cmd). The desktop UI uses Chinese labels and needs Tk. The CLI works without a desktop.

~~~sh
uv sync --locked
uv run docxfoundry doctor
uv run docxfoundry demo scratch/example
uv run docxfoundry desktop
~~~

Choose `input.docx` and `policy.yaml` in `scratch/example`. Preview changes with **预览改动**, then save a separate copy with **排版另存**. To reproduce this in the terminal, run the first two commands below. The last step needs desktop Word on Windows.

~~~sh
uv run docxfoundry plan scratch/example/input.docx -p scratch/example/policy.yaml
uv run docxfoundry apply scratch/example/input.docx -p scratch/example/policy.yaml -o scratch/ready.docx
uv run docxfoundry publish scratch/ready.docx -p scratch/example/policy.yaml -o scratch/release
~~~

Open `scratch/release/review.html` to inspect page pairs and export findings. For a PDF you already have, use `uv run docxfoundry audit report.pdf -p print.yaml --html review.html --summary`. The HTML contains page images. Keep it as private as the original file.

## <img src="docs/art/convert.svg" width="22" alt=""> Choose the output you need

| Goal | Mode | What survives |
|---|---|---|
| Print a Word template | `word` or `office` | Layout from Microsoft Word or LibreOffice, respectively |
| Typeset a paper | `latex` | Text, supported equations and tables in a new LaTeX layout |
| Rebuild an editable PDF | `layout` or `reflow` | Paragraphs and tables inferred by pdf2docx or Word PDF Reflow |
| Read a scan | `ocr` | Recognized text with page breaks |
| Keep a page image | `facsimile` | One image per page, without editable text |
| Extract text or exchange Markdown | `text`, `markdown`, `compose` | Extracted lines or document structure |

[Install the selected engine](docs/conversion.md) before running this example. The [sample PDF](examples/sampling.pdf) was compiled from the [bilingual source](examples/sampling.md) through Word and LaTeX. Page breaks change during reflow. Keep the original DOCX when you need native equations, comments or fields.

~~~sh
uv run docxfoundry convert examples/sampling.md --mode compose -o scratch/sampling.docx
uv run docxfoundry convert scratch/sampling.docx --mode latex -o scratch/typeset.pdf
uv run docxfoundry convert scratch/typeset.pdf --mode layout -o scratch/recovered.docx
~~~

<details><summary>View the typeset paper</summary>

<img src="docs/art/academic.png" alt="Chinese and English typesetting, mathematical equation and data table" width="560">

</details>

## <img src="docs/art/agent.svg" width="22" alt=""> Give an agent one concrete edit

Search inside table cells, target one occurrence, and submit several changes against the same source revision. [This example](examples/review.json) edits a heading and comments on a specimen label. Replace `REVISION` with the value returned by `read`. Remove `--preview` to write the document.

~~~sh
uv run docxfoundry read scratch/example/input.docx --query "Batch 1.1"
uv run docxfoundry patch scratch/example/input.docx --edits examples/review.json --author Reviewer --expect REVISION -o scratch/reviewed.docx --preview
~~~

The [MCP guide](docs/agents.md) covers all 12 tools. A client can request a single page image, inspect only matching paragraphs, or receive audit exceptions. External conversion programs require explicit opt-in.

## <img src="docs/art/book.svg" width="22" alt=""> Integrate and contribute

~~~python
from pathlib import Path
from docxfoundry import Profile, format_doc, plan

source = Path("scratch/example/input.docx")
profile = Profile.load(Path("scratch/example/policy.yaml"))
proposal = plan(source, profile)
format_doc(source, profile, Path("scratch/formatted.docx"), expected=proposal["revision"])
~~~

[CLI and Python recipes](docs/recipes.md) · [Scope and comparison](docs/scope.md) · [Contributing](CONTRIBUTING.md)

Checks cover configured paper dimensions, running heads, folios and horizontal anchors. Image-only pages and complex floating layouts need visual review. Run Word, TeX, Quarto and other external converters only on trusted material.
