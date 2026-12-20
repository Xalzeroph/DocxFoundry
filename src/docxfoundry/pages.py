"""PDF measurements. Coordinates use physical page numbers and millimetres."""

import base64
from io import BytesIO
from pathlib import Path
from threading import RLock

import pypdfium2 as pdfium
from pypdfium2 import raw

from .profile import Profile

# PDFium requires serial API access within one process.
PDF_LOCK = RLock()
POINT = 25.4 / 72


def compact(s: str) -> str:
    return "".join(s.split())


def lines(text, height):
    # PDFium character indices may differ from Python string indices (ligatures).
    start = 0
    count = text.count_chars()
    for end in range(count + 1):
        if end < count and raw.FPDFText_GetUnicode(text, end) not in (10, 13):
            continue
        left, start = start, end + 1
        if left == end:
            continue
        value = text.get_text_range(left, end - left)
        if not value.strip():
            continue
        while left < end and chr(raw.FPDFText_GetUnicode(text, left)).isspace():
            left += 1
        x, low, _, high = text.get_charbox(left, loose=True)
        yield ((height - (low + high) / 2) * POINT, x * POINT, value.strip())


def preview(page, width):
    bitmap = page.render(scale=width / page.get_width())
    try:
        out = BytesIO()
        bitmap.to_pil().convert("RGB").save(out, "JPEG", quality=82)
        return base64.b64encode(out.getvalue()).decode("ascii")
    finally:
        bitmap.close()


def _measure(path: Path, profile: Profile, images: bool) -> dict:
    rows: list[dict] = []
    issues = []
    section = 1
    unmeasured = []

    def flag(code, page, expected, actual):
        issues.append(dict(code=code, page=page, expected=expected, actual=actual))

    with PDF_LOCK, pdfium.PdfDocument(path) as document:
        size = len(document)
        for n in range(1, size + 1):
            section = profile.page_sections.get(n, section)
            layout = profile.layout(section)
            page = document[n - 1]
            try:
                width, height = page.get_size()
                text = page.get_textpage()
                try:
                    spans = sorted(lines(text, height))
                finally:
                    text.close()
                row: dict = dict(
                    page=n, width_mm=round(width * POINT, 2), height_mm=round(height * POINT, 2)
                )
                if images:
                    row["thumbnail"] = preview(page, 1200)
                rows.append(row)
            finally:
                page.close()
            for dim, actual in [("width", width), ("height", height)]:
                expected = getattr(layout, dim)
                if abs(actual * POINT - expected) > profile.tolerance_mm:
                    flag("paper." + dim, n, expected, round(actual * POINT, 2))
            body = [s for s in spans if layout.top <= s[0] <= height * POINT - layout.bottom]
            if not spans:
                unmeasured.append(n)
                row["unmeasured"] = True
            row["section"] = section
            head = profile.headers
            if head and n >= head.from_page:
                expected = head.odd if n % 2 else head.even
                actual = " ".join(s[2] for s in spans if s[0] < layout.top)
                if compact(actual) != compact(expected):
                    flag("header.text", n, expected, actual)
            if n < profile.body_page:
                continue
            if profile.folio:
                expected = profile.folio.replace("{n}", str(n - profile.body_page + 1))
                actual = " ".join(s[2] for s in spans if s[0] > height * POINT - layout.bottom)
                if compact(actual) != compact(expected):
                    flag("footer.text", n, expected, actual)
            if profile.anchor != "none":
                target = layout.origin(n)
                row["expected_mm"] = target
                if not body:
                    flag("anchor.missing", n, target, None)
                    continue
                x = body[0][1] if profile.anchor == "first" else min(s[1] for s in body)
                row["x_mm"] = round(x, 2)
                if abs(x - target) > profile.tolerance_mm:
                    flag("anchor.x", n, target, round(x, 2))
    if size < profile.body_page:
        flag("body.missing", None, profile.body_page, size)
    if profile.headers and size < profile.headers.from_page:
        flag("header.missing", None, profile.headers.from_page, size)
    if profile.section_mm and not profile.page_sections:
        raise ValueError("Map physical section starts in page_sections before auditing a mixed layout")
    return {
        "status": "issues" if issues else "incomplete" if unmeasured else "pass",
        "profile": profile.name,
        "tolerance_mm": profile.tolerance_mm,
        "file": path.name,
        "checks": ["paper"]
        + (["header"] if profile.headers else [])
        + (["footer"] if profile.folio else [])
        + (["anchor"] if profile.anchor != "none" else []),
        "pages": rows,
        "issues": issues,
        "unmeasured": unmeasured,
    }


def _compare(current: dict, prior: dict) -> dict:
    """Pair by physical page and check. Missing pages cannot count as fixes."""
    pages = current["pages"]
    old = prior["pages"]
    shared = min(len(old), len(pages))

    def indexed(report):
        return {
            (i["page"], "anchor" if i["code"].startswith("anchor.") else i["code"]): i
            for i in report["issues"]
        }

    then, now = indexed(prior), indexed(current)

    def comparable(page):
        return (
            page is not None
            and page <= shared
            and not (pages[page - 1].get("unmeasured") or old[page - 1].get("unmeasured"))
        )

    resolved = []
    for key, issue in then.items():
        page = key[0]
        if key not in now and comparable(page):
            resolved.append(issue)
    for key, issue in now.items():
        page = key[0]
        issue["change"] = ("persistent" if key in then else "new") if comparable(page) else "unpaired"
    for i in range(shared):
        current_page, before = pages[i], old[i]
        current_page["baseline"] = before
        if "x_mm" in current_page and "x_mm" in before:
            current_page["shift_mm"] = round(current_page["x_mm"] - before["x_mm"], 2)
    return dict(
        file=prior["file"],
        page_count=len(old),
        resolved=resolved,
        added_pages=list(range(shared + 1, len(pages) + 1)),
        removed_pages=list(range(shared + 1, len(old) + 1)),
        unmeasured=prior["unmeasured"],
        new=sum(i["change"] == "new" for i in now.values()),
        persistent=sum(i["change"] == "persistent" for i in now.values()),
    )


def audit(path: Path, profile: Profile, *, images: bool = False, baseline: Path | None = None) -> dict:
    """Assess current pages and optionally pair measurements from an earlier export."""
    result = _measure(path, profile, images)
    if baseline:
        result["comparison"] = _compare(result, _measure(baseline, profile, images))
    return result


def summary(report: dict) -> dict:
    """Return review evidence without embedding page data in a tool response."""
    return {k: v for k, v in report.items() if k != "pages"} | {"page_count": len(report["pages"])}
