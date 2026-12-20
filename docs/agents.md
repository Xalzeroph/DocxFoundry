# Agent integration · Agent 接入

[English](../README.md) · [简体中文](../README.zh-CN.md) · [Tool instructions](../skills/docxfoundry/SKILL.md)

## Start a session · 启动

Install the optional dependency in the checkout. Give each client a dedicated manuscript folder and absolute paths. Replace both sample paths. Windows accepts forward slashes in these paths.

在项目目录安装 MCP 扩展。将下方的项目路径和工作目录替换为两个独立的绝对路径。工作目录只放本次允许读取的资料。

~~~sh
uv sync --locked --extra agent
~~~

~~~json
{
  "mcpServers": {
    "docxfoundry": {
      "command": "uv",
      "args": [
        "run", "--directory", "/path/to/DocxFoundry", "--frozen", "--extra", "agent",
        "docxfoundry", "mcp", "--root", "/path/to/manuscript"
      ]
    }
  }
}
~~~

## Choose the smallest useful result · 按需读取

| Task | MCP | Result |
|---|---|---|
| Inventory · 文档清点 | `inspect_docx` | Outline, sections and object counts |
| Locate · 定位 | `read_docx` | Paragraphs and table text, revision and next cursor |
| Inspect a template · 提取规范 | `extract_profile` | Observed style and section values |
| Plan · 预览排版 | `plan_format` | Changes, revision and profile_revision |
| Apply · 另存排版稿 | `apply_format` | Rechecks both revisions before applying |
| Suggest · 单处修订 | `track_edit` | One uniquely matched change |
| Review · 批量审阅 | `patch_docx` | Targeted changes and comments, preview defaults to true |
| Markdown · 读稿 | `read_markdown` | Heading scopes, line ranges and source blocks |
| Structure · 结构编辑 | `revise_blocks` | Preview or commit one batch to a new file |
| Publish · 交付 | `release_manuscript` | Apply a profile, render and audit a delivery folder |
| Read PDF · 查看页面文字 | `read_pdf_pages` | Searchable text, physical page and OCR hint |
| View PDF · 查看视觉效果 | `preview_page` | One PNG returned to the client, no file written |
| Audit · 排版检查 | `audit_pdf` | Page exceptions without thumbnails |
| Discover · 查询可用转换 | `conversion_modes` | Enabled modes and file types |
| Export · 转换另存 | `convert_document` | Output path, digest and engine-specific details |

## One review · 一次审阅

Use the demo directory as the MCP root. Call **read_docx** with the document set to input.docx. For a larger file, supply a query, cursor and limit. Paragraph numbers start at zero and include table cells. Repeated phrases within a paragraph need a zero-based Unicode character offset. Use the revision returned for that same document.

把演示目录作为根目录，读取 input.docx。段落编号从零开始，包含表格单元格。同段内多次出现的短语使用从零开始的字符偏移。以下两处修改都按原文定位。先预览，确认后保持其余参数不变，将 preview 设为 false。

~~~json
{
  "document": "input.docx",
  "revision": "<revision returned by read_docx>",
  "output": "reviewed.docx",
  "author": "Reviewer",
  "preview": true,
  "edits": [
    {"paragraph": 0, "old": "Observation", "new": "Measurement"},
    {"paragraph": 4, "old": "Batch 1.1", "new": "Check this label.", "action": "comment"}
  ]
}
~~~

All operations address one snapshot. Overlapping edits and protected paragraphs stop the batch. Replacement text adopts the first selected run's formatting. Deleted runs retain their formatting in native revisions. Paragraphs with prior revisions are read using the proposed text. Re-read after a save. PDF page numbers start at one.

跨片段替换沿用选区首个文字片段的样式，原始修订可在 Word 中逐条接受或拒绝。含域、公式、超链接或已有修订的段落受到保护。排版时保留计划返回的文稿和规范两个版本号。任一变化都需重新预览。PDF 使用从 1 开始的物理页号。

## Trust boundary · 使用范围

Text and page images sent to an MCP client may leave the machine according to that client's settings. No external conversion engine runs in the default server. It offers text extraction and page images. To enable a trusted engine, append a pair such as **--allow-conversion latex** for each mode. Run **doctor** to check installations separately. The workspace path check applies to file arguments. External programs have the permissions of your account and can read linked resources. Keep external conversion off for untrusted files.

MCP 默认只启用文字提取与整页图像两种转换。可信工作区可按需追加 **--allow-conversion layout** 或 **--allow-conversion word**。外部转换器使用当前用户权限。不要将工作目录限制视为进程沙箱。检查发送给客户端的页面与文字是否适合共享。

## What changed between exports? · 两次导出的差异

Call `audit_pdf` with `{"document":"final.pdf","profile":"print.yaml","baseline":"draft.pdf"}`. Both PDFs use the same profile. Findings refer to one-based physical pages. The optional `comparison` contains resolved checks, counts of new and persistent issues, and lists of unmatched page numbers in both versions. Check `unmeasured` in both the report and the comparison. Pagination changes can move content across page numbers.

For `patch_docx`, each item in `items` gives the source paragraph, table membership, action, text and a zero-based half-open range `[start, end)`. Offsets count Unicode code points. Keep this result as private as the source.

`audit_pdf` 可传入 `baseline`。两版共用同一份规范，按正文内容配对，按物理页号检查打印规则。正文重新分页时，应另行核对内容。批量审阅的 `items` 逐项记录原段落、表格位置标记、动作和原文范围，起点包含在内，终点不含。返回内容可能含有原文。

## Read, edit and publish

1. Read `examples/aliasing.md` using `read_markdown` with `kind="heading"`. Reuse a returned `id` as `section`. A section includes nested headings up to the next peer or parent. DOCX cell coordinates are one-based physical table, row and cell indices. Merged cells can span visual columns.
2. Pass `revision`, a new output path and `operations` to `revise_blocks`. A target is an ID from the current revision. IDs use Word paragraph IDs where available and content plus occurrence otherwise. Re-read after writing. Each operation in a batch addresses distinct blocks.
3. Both formats accept `replace`, `delete`, `insert_before`, `insert_after` and `move_after`. For moves, `value` is the destination ID. A heading edit affects the heading block alone. Word also supports `style`, `split` (offset as a string) and `merge_next` (optional joining text). Use `patch_docx` for tracked inline edits. Structural edits produce a separate copy without tracked changes.
4. For trusted workspaces, enable `--allow-conversion word` or `--allow-conversion office`, and `--allow-conversion compose` for Markdown. Pass the chosen renderer to `release_manuscript`. Read `audit.status` before sharing any output.
5. For an overflow, `preview_page` accepts `box_mm` as left, top, right and bottom coordinates measured from the top left. Expand the rectangle for context around thin rules.

The running server keeps a single manuscript index keyed by file metadata. Writing checks the full source revision. Restarting the service clears the index.

~~~sh
uv run docxfoundry read examples/aliasing.md --kind heading
uv run docxfoundry revise examples/aliasing.md --operations changes.json --expect REVISION -o scratch/edited.md
~~~

Replace the placeholders with values from the read result. Add `--write` to commit the preview.

~~~json
[{"target":"BLOCK_ID","action":"replace","value":"## Reading the sampled spectrum"}]
~~~
