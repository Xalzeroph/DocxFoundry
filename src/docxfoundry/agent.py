"""Small MCP surface. Compilers and desktop automation stay out of the server."""

from pathlib import Path

from . import Profile, audit, edit, extract, format_doc, inspect, plan


def serve(root: Path):
    from mcp.server.fastmcp import FastMCP

    root = root.resolve(strict=True)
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
        """Preview layout changes. Keep the returned revision for apply_format."""
        return plan(local(document), rules(profile))

    @service.tool()
    def apply_format(document: str, profile: str, output: str, revision: str) -> dict[str, object]:
        """Apply a reviewed profile to a new DOCX if the source is unchanged."""
        if not revision:
            raise ValueError("Plan first")
        return format_doc(local(document), rules(profile), local(output), revision)

    @service.tool()
    def track_edit(
        document: str, output: str, revision: str, old: str, new: str, author: str
    ) -> dict[str, object]:
        """Suggest a native tracked change to one unique phrase in a new DOCX."""
        if not revision or not author.strip():
            raise ValueError("Provide a revision and author")
        edit(local(document), local(output), old, new, author, revision)
        return {"document": output}

    @service.tool()
    def audit_pdf(document: str, profile: str) -> dict[str, object]:
        """Return measured page exceptions without images or the full document."""
        report = audit(local(document, (".pdf",)), rules(profile))
        report["page_count"] = len(report.pop("pages"))
        return report

    service.run(transport="stdio")
