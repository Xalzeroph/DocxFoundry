# DocxFoundry

**Review Word documents against the page your reader will see.**

[中文使用指南](docs/zh.md) · [Profile reference](docs/policy.md) · [Agent guide](skills/docxfoundry/SKILL.md) · [Contributing](CONTRIBUTING.md)

在 Windows 上安装 [uv](https://docs.astral.sh/uv/) 后，双击 [start.cmd](start.cmd) 打开工作台。可先用示例文档体验双页对照，再导入自己的 Word 文档。

A report had a 10 mm gutter in every Word section. Its headings still moved 10 mm on alternate pages. When we fixed the binding, 15 running heads changed. DocxFoundry measures each condition separately in the exported PDF and keeps the Word document editable.

| What you need | Entry point |
|---|---|
| Inspect a report without writing code | Local desktop workbench and portable HTML page review |
| Repair a layout | Named styles, section geometry and plain running heads from one YAML or JSON profile |
| Change a sentence | Unique plain-text anchor, optional native Word revision, guarded source revision |
| Ship DOCX and PDF | Desktop Word updates fields, reopens the saved document and renders the PDF |
| Automate a project | Python API, CLI JSON, six workspace-scoped MCP tools and an agent skill |

![Two synthetic Word pages aligned to the same 35 mm guide](docs/preview.png)

## Try it on a synthetic document

Install [uv](https://docs.astral.sh/uv/), then run these commands in a fresh checkout. No model, account or API key is needed.

```sh
uv sync --locked
uv run docxfoundry doctor
uv run docxfoundry demo scratch/example
uv run docxfoundry desktop
```

Open `scratch/example/input.docx` and `scratch/example/policy.yaml` in the desktop workbench. Preview the changes, then write to a new file. The desktop UI requires Tk. For the same job from a terminal:

```sh
uv run docxfoundry plan scratch/example/input.docx -p scratch/example/policy.yaml
uv run docxfoundry apply scratch/example/input.docx -p scratch/example/policy.yaml -o scratch/example/ready.docx
uv run docxfoundry plan scratch/example/ready.docx -p scratch/example/policy.yaml
```

The second plan should have an empty changes list. A zero-change plan still needs a rendered check. On Windows with desktop Microsoft Word installed, run:

```sh
uv run docxfoundry publish scratch/example/ready.docx -p scratch/example/policy.yaml -o scratch/release
```

Open `scratch/release/review.html`. Click a page number to compare adjacent pages, toggle the measured guides or export the findings as JSON. The report embeds images locally. Treat it as a copy of the source document.

On any supported host with an existing text PDF:

```sh
uv run docxfoundry audit report.pdf -p print.yaml --html review.html --summary
```

The CLI returns 0 on success and 2 for audit findings or unmeasurable pages. An invalid invocation also returns 2. Check the JSON status. Other operational failures return a nonzero code. Output files must be new.

## Start from a template

```sh
uv run docxfoundry inspect template.docx
uv run docxfoundry extract template.docx -o observed.yaml
# Read the specification and revise the inferred settings before applying them.
uv run docxfoundry reference -p observed.yaml -o styles.docx
uv run docxfoundry compile chapter.md --reference-doc styles.docx -o body.docx
uv run docxfoundry publish template.docx --bookmark Body --insert body.docx -o filled
```

Markdown requires Pandoc or Quarto on PATH. For a trusted single-file Quarto project, provide a .qmd input. Inserting into an explicit bookmark requires Word. For existing drafts, `apply` works on the DOCX package directly. The observed settings of a template may disagree with its written instructions or screenshots. Keep the decisions in the profile's evidence map.

## Edit with a reviewer

```sh
uv run docxfoundry edit scratch/example/input.docx --old Observation --new Observations --author Reviewer -o scratch/suggestion.docx
```

Accept or reject the change in Word. Text editing is deliberately scoped to one occurrence in one plain body run. For concurrent work, pass the revision returned by `plan` as `--expect` to `apply` or `edit`.

## Integrate

```python
from pathlib import Path
from docxfoundry import Profile, audit, plan, format_doc

source = Path("report.docx")
profile = Profile.load(Path("print.yaml"))
proposal = plan(source, profile)
format_doc(source, profile, Path("revised.docx"), expected=proposal["revision"])
# Use a PDF rendered from the file you intend to review.
print(audit(Path("revised.pdf"), profile)["issues"])
```

For a local MCP client, start a stdio server with an explicit workspace. Use absolute paths and a dedicated project directory. Install the extra once with `uv sync --locked --extra agent`.

```json
{
  "mcpServers": {
    "docxfoundry": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/DocxFoundry", "--frozen", "--extra", "agent", "docxfoundry", "mcp", "--root", "/path/to/manuscript"]
    }
  }
}
```

The server supports `inspect_docx`, `extract_profile`, `plan_format`, `apply_format`, `track_edit` and `audit_pdf`. It has no subprocess, compiler or Office automation endpoint. It returns selected document text to the calling client. Review the client's data policy before connecting private material.

## Boundaries

- PDF checks cover paper size and configured horizontal anchors, running heads and page labels. Scanned pages need visual review. Full typography, OCR, floating object overlap and aesthetic quality are outside the current audit.
- `publish` needs an interactive Windows session and trusted files. Desktop Word determines the final layout. PDFium reads that result. A different renderer can paginate differently.
- Only explicitly configured properties are in scope. Test header changes on a copy when numbering restarts, especially if the displayed and physical parity differ.
- Review the [policy semantics](docs/policy.md) before using a new template. Keep real documents outside the source repository.

## Implementation

Python 3.12–3.14, uv, python-docx, lxml, PDFium through pypdfium2, Pillow, Pydantic, Click and optional MCP / Windows COM. Reusable policy and document operations are shared across clients. Pandoc, Quarto and Microsoft Word remain separate installations. The synthetic demo is generated locally.
