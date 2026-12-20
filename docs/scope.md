# Capability map · 能力对照

These are feature areas, not benchmark scores. The links identify the comparison targets. No external service or proprietary component is bundled.

| Reference | Available in DocxFoundry | Outside this version |
|---|---|---|
| [docx-format](https://github.com/sakzero/docx-format), [DocFormatTool](https://github.com/NeoHotaru/DocFormatTool) | Style extraction, layout planning, Word export and PDF checks | Exhaustive direct-formatting correction and institution-specific rule packs |
| [Format Agent](https://github.com/KaguraNanaga/format-agent-workbench), [paper_format_agent](https://github.com/zxyasfas/paper_format_agent) | Editable output, native comments, preview, body text and object inventory checks | Autonomous resolution of contradictory templates, screenshots and exceptions |
| [academic-word-codex-skill](https://github.com/dongtingshuo/academic-word-codex-skill) | Bookmark insertion, TOC refresh, page review | Full citation validation and automatic floating-object collision repair |
| [Stemma](https://github.com/stemma-sh/stemma), [SuperDoc](https://docs.superdoc.dev/) | Revision-bound edits, multi-run selection, table text, comments, multi-run splits, block comparisons, a single MCP tool | Live collaboration, revision merging and arbitrary multi-paragraph ranges |
| [OfficeCLI](https://github.com/iOfficeAI/OfficeCLI) | CLI, page PNG, offline HTML and JSON | Spreadsheet and slide editing |
| [Quarto](https://quarto.org/) and [Pandoc](https://pandoc.org/) | Uses the installed tools for reference documents, manuscript builds and LaTeX export | General-purpose project execution via MCP |
| [pdf2docx](https://github.com/ArtifexSoftware/pdf2docx) | Calls its installed converter in layout mode | Lossless recovery of original equations and reference fields |
| [MarkItDown](https://github.com/microsoft/markitdown) | Local PDF and Word extraction to Markdown, linked MCP operations | Remote URI import and broad media ingestion |
| Word Copilot, Aspose.Words and institutional validators | Local review tools, per-page measurements and editable reports | Embedded copilot, proprietary layout engine, live Word selection and institutional review services |

## Reproduce the examples · 复现样例

Generate the four-page artificial document with `demo`. The supplied review edits one title and comments on one cell. Inspect for one insertion, one deletion and one comment. On the bilingual [sampling example](../examples/sampling.md), the source compiled to six math objects and one table. After PDF export and structural reimport, the sample retained an editable table but lost the native math objects. Keep the source for equation editing.

本表记录相同任务下能做什么、还缺什么。不同软件的运行环境、字体和输入文件会影响结果。当前没有覆盖全部产品的统一性能评测。
