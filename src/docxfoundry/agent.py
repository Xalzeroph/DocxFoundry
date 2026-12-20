"""Small MCP surface. External conversion engines are opt-in."""

from pathlib import Path

from . import (
    Change,
    Edit,
    Profile,
    Session,
    audit,
    convert,
    edit,
    extract,
    format_doc,
    inspect,
    patch,
    plan,
    read_pdf,
    render_page,
    restructure,
)
from .pages import summary


def serve(root: Path, allow_conversion: tuple[str, ...] = ()):
    from mcp.server.fastmcp import FastMCP, Image

    root = root.resolve(strict=True)
    session = Session()
    service = FastMCP("DocxFoundry")

    def local(name: str, extensions=(".docx",)):
        path = (root / name).resolve()
        if not path.is_relative_to(root) or path.suffix.lower() not in extensions:
            raise ValueError("Use a matching file under the selected workspace")
        return path

    def rules(name):
        return Profile.load(local(name, (".json", ".yaml", ".yml")))

    @service.tool()
    def inspect_docx(document: str) -> dict[str, object]:
        """Inspect headings, sections, editable object counts and the current revision."""
        return inspect(local(document))

    @service.tool()
    def extract_profile(document: str) -> dict[str, object]:
        """Return observed settings, without treating them as verified instructions."""
        return extract(local(document)).model_dump(mode="json", exclude_none=True)

    @service.tool()
    def plan_format(document: str, profile: str) -> dict[str, object]:
        """Preview layout changes. Keep revision and profile_revision for apply_format."""
        return plan(local(document), rules(profile))

    @service.tool()
    def apply_format(
        document: str, profile: str, output: str, revision: str, profile_revision: str
    ) -> dict[str, object]:
        """Apply a reviewed profile to a new DOCX if the source is unchanged."""
        current = rules(profile)
        if not revision or current.revision != profile_revision:
            raise ValueError("Document or policy changed. Plan again.")
        return format_doc(local(document), current, local(output), revision)

    @service.tool()
    def track_edit(
        document: str, output: str, revision: str, old: str, new: str, author: str
    ) -> dict[str, object]:
        """Suggest a native tracked change to one unique phrase in a new DOCX."""
        if not revision or not author.strip():
            raise ValueError("Provide a revision and author")
        result = edit(local(document), local(output), old, new, author, revision)
        result["document"] = output
        return result

    @service.tool()
    def audit_pdf(document: str, profile: str, baseline: str | None = None) -> dict[str, object]:
        """Return measured page exceptions without images or the full document."""
        earlier = local(baseline, (".pdf",)) if baseline else None
        return summary(audit(local(document, (".pdf",)), rules(profile), baseline=earlier))

    @service.tool()
    def read_docx(
        document: str,
        query: str = "",
        cursor: int = 0,
        limit: int = 20,
        section: str | None = None,
        kind: str | None = None,
    ) -> dict[str, object]:
        """Read Word blocks and cell coordinates. Use kind=heading then section with a heading id."""
        return session.read(
            local(document), query=query, cursor=cursor, limit=limit, section=section, kind=kind
        )

    @service.tool()
    def read_markdown(
        document: str,
        query: str = "",
        cursor: int = 0,
        limit: int = 20,
        section: str | None = None,
        kind: str | None = None,
    ) -> dict[str, object]:
        """Read Markdown source blocks with line ranges, ids, heading hierarchy and revision."""
        return session.read(
            local(document, (".md",)),
            query=query,
            cursor=cursor,
            limit=limit,
            section=section,
            kind=kind,
        )

    @service.tool()
    def revise_blocks(
        document: str, output: str, revision: str, operations: list[Change], preview: bool = True
    ) -> dict[str, object]:
        """Structural edits by target id. For move_after, value is the destination id. Word split uses a string offset. Writes a copy without tracked changes."""
        path = local(document, (".md", ".docx"))
        result = restructure(
            path, local(output, (path.suffix.lower(),)), operations, revision, preview=preview
        )
        if not preview:
            result["document"] = output
        return result

    @service.tool()
    def read_pdf_pages(
        document: str, start: int = 1, limit: int = 1, query: str = ""
    ) -> dict[str, object]:
        """Read or search PDF pages. Physical page numbers start at one."""
        return read_pdf(local(document, (".pdf",)), start, limit, query)

    @service.tool()
    def preview_page(
        document: str,
        page: int = 1,
        dpi: int = 144,
        box_mm: tuple[float, float, float, float] | None = None,
    ) -> Image:
        """Return a PNG for one page or crop to box_mm [left,top,right,bottom] in mm from top left."""
        return Image(data=render_page(local(document, (".pdf",)), page, dpi, box_mm), format="png")

    @service.tool()
    def patch_docx(
        document: str, output: str, revision: str, edits: list[Edit], author: str, preview: bool = True
    ) -> dict[str, object]:
        """Prepare native revisions and comments. Use preview=false to save. All offsets refer to the original paragraph."""
        if not author.strip():
            raise ValueError("Specify the reviewer")
        result = patch(local(document), local(output), edits, revision, author, preview=preview)
        if not preview:
            result["document"] = output
        return result

    @service.tool()
    def conversion_modes() -> dict[str, object]:
        """List allowed conversions. No Office or compiler subprocess is enabled by default."""
        from .conversion import ROUTES

        return {name: dict(source=a, target=b) for name, (a, b) in ROUTES.items() if name in allowed}

    allowed = {"text", "facsimile", "pdf-md", "recover-word", "recover-md", *allow_conversion}

    @service.tool()
    def convert_document(
        document: str,
        output: str,
        mode: str,
        revision: str | None = None,
        dpi: int = 200,
        language: str = "eng",
        font: str | None = None,
        toc: bool = False,
        tex: str = "xelatex",
        from_section: int = 1,
        embed_source: bool = False,
    ) -> dict[str, object]:
        """Convert to a new file. Check conversion_modes first. Facsimile pages are images, text mode extracts editable lines."""
        if mode not in allowed:
            raise ValueError("Engine disabled. See conversion_modes.")
        result = convert(
            local(document, (".pdf", ".docx", ".md", ".tex")),
            local(output, (".pdf", ".docx", ".md", ".tex")),
            mode,
            expected=revision,
            dpi=dpi,
            language=language,
            font=font,
            toc=toc,
            tex=tex,
            from_section=from_section,
            embed_source=embed_source,
        )
        result["document"] = output
        return result

    @service.tool()
    def release_manuscript(
        document: str,
        profile: str,
        folder: str,
        revision: str,
        renderer: str = "word",
        baseline: str | None = None,
    ) -> dict[str, object]:
        """Format, render, audit and return a release receipt. Renderer must be enabled, plus compose for Markdown."""
        from .publication import publish_manuscript

        src = local(document, (".md", ".docx"))
        if renderer not in allowed or (src.suffix.lower() == ".md" and "compose" not in allowed):
            raise ValueError("Enable the selected renderer and any required compose conversion")
        if not revision:
            raise ValueError("Pass the current revision")
        return publish_manuscript(
            src,
            rules(profile),
            local(folder, ("",)),
            renderer=renderer,
            baseline=local(baseline, (".pdf",)) if baseline else None,
            expected=revision,
        )

    service.run(transport="stdio")
