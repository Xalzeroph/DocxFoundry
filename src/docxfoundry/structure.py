"""Atomic structural edits against a single manuscript revision."""

from copy import deepcopy
from pathlib import Path
from typing import Literal

from docx.text.paragraph import Paragraph
from pydantic import BaseModel, ConfigDict

from .document import load_doc, revision, xml
from .engine import output
from .manuscript import Index


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: str
    action: Literal[
        "replace",
        "delete",
        "insert_before",
        "insert_after",
        "move_after",
        "style",
        "split",
        "merge_next",
    ]
    value: str = ""


def _markdown(data, changes):
    bom = b"\xef\xbb\xbf" if data.startswith(b"\xef\xbb\xbf") else b""
    source = data.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in source else "\n"
    sep = newline * 2
    edits = []
    for op, row, other in changes:
        start, end = row["start"], row["end"]
        value = op.value.replace("\r\n", "\n").replace("\n", newline)
        match op.action:
            case "replace":
                edits.append((start, end, value))
            case "insert_before":
                edits.append((start, start, value + sep))
            case "insert_after":
                edits.append((end, end, sep + value))
            case "delete":
                edits.append((start, end, ""))
            case "move_after":
                edits.extend([(start, end, ""), (other["end"], other["end"], sep + row["text"])])
            case _:
                raise ValueError("For Markdown, replace a block to change its internal structure")
    parts = []
    cursor = 0
    for a, b, text in sorted(edits, key=lambda e: e[0]):
        parts.extend((source[cursor:a], text))
        cursor = b
    parts.append(source[cursor:])
    return bom + "".join(parts).encode()


def _word(doc, changes):
    nodes = doc.element.body.xpath(".//w:p[not(ancestor::w:p)]")

    def plain(p):
        if p._p.xpath("./*[not(self::w:r or self::w:pPr)]|./w:r/*[not(self::w:rPr or self::w:t)]"):
            raise ValueError("Selection contains a non-text object")

    for op, row, other in changes:
        node = nodes[row["paragraph"]]
        p = Paragraph(node, doc)
        if row["protected"] or (other and other["protected"]):
            raise ValueError("Protected Word block")
        if row["table"] and op.action not in {"replace", "style"}:
            raise ValueError("Use replace or style inside cells")
        if op.action == "style":
            p.style = op.value
        elif op.action in {"insert_after", "insert_before"}:
            new = xml("p")
            (node.addnext if op.action == "insert_after" else node.addprevious)(new)
            Paragraph(new, doc).add_run(op.value)
        elif op.action == "move_after":
            target = nodes[other["paragraph"]]
            if target.getparent() is not node.getparent():
                raise ValueError("Cannot move between containers")
            target.addnext(node)
        elif op.action == "delete":
            plain(p)
            node.getparent().remove(node)
        elif op.action == "merge_next":
            tail = nodes[other["paragraph"]]
            if node.getnext() is not tail:
                raise ValueError("Merge needs adjacent paragraphs")
            plain(p)
            plain(Paragraph(tail, doc))
            if op.value:
                p.add_run(op.value)
            node.extend(tail.xpath("./w:r"))
            tail.getparent().remove(tail)
        else:
            plain(p)
            if len(p.runs) > 1:
                raise ValueError("Use patch for text spanning several styled runs")
            run = p.runs[0] if p.runs else p.add_run()
            if op.action == "replace":
                run.text = op.value
            else:
                pos = int(op.value)
                if not 0 < pos < len(run.text):
                    raise ValueError("Split offset must be inside the paragraph")
                new = xml("p")
                if node.pPr is not None:
                    new.append(deepcopy(node.pPr))
                new.append(deepcopy(run._r))
                node.addnext(new)
                Paragraph(new, doc).runs[0].text = run.text[pos:]
                run.text = run.text[:pos]


def restructure(
    path: Path, dest: Path, operations: list[Change], expected: str, *, preview: bool = True
):
    if not operations or not expected or revision(path) != expected:
        raise ValueError("Read the source and submit changes with its current revision")
    suffix = path.suffix.lower()
    doc = None if suffix == ".md" else load_doc(path)
    index = Index.build(path, doc)
    by_id = {row["id"]: row for row in index.rows}
    changes = []
    used = set()
    for op in operations:
        row = by_id[op.target]
        other = None
        if op.action == "move_after":
            other = by_id[op.value]
        if op.action == "merge_next":
            i = row["paragraph"] + 1
            if i == len(index.rows):
                raise ValueError("No next paragraph")
            other = index.rows[i]
        for target in (row, other):
            if target is None:
                continue
            if target["id"] in used:
                raise ValueError("Overlapping operations")
            used.add(target["id"])
        changes.append((op, row, other))
    result = dict(
        preview=preview,
        source_revision=expected,
        items=[
            op.model_dump() | dict(paragraph=row["paragraph"], original=row["text"])
            for op, row, _ in changes
        ],
    )
    if doc is not None:
        _word(doc, changes)
    else:
        data = _markdown(path.read_bytes(), changes)
    if revision(path) != expected:
        raise ValueError("Source changed during editing")
    if not preview:
        with output(dest, suffix) as tmp:
            if doc is not None:
                doc.save(str(tmp))
            else:
                tmp.write_bytes(data)
            if revision(path) != expected:
                raise ValueError("Source changed before publication")
        result.update(document=str(dest), revision=revision(dest))
    return result
