"""Format, render and inspect the same artifact under one profile."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .artifacts import RevisionConflict, write
from .conversion import convert
from .document import revision
from .engine import compile_source, finalize, format_doc
from .headers import office_print_copy
from .pages import audit, summary
from .profile import Profile
from .review import save


def publish_manuscript(
    source: Path,
    profile: Profile,
    folder: Path,
    *,
    renderer: str = "word",
    baseline: Path | None = None,
    expected: str | None = None,
):
    if folder.exists():
        raise FileExistsError(folder)
    version = revision(source)
    if expected and version != expected:
        raise RevisionConflict("Source changed. Read again.")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as temp:
        work = Path(temp)
        manuscript = source
        if source.suffix.lower() == ".md":
            manuscript = work / "compiled.docx"
            compile_source(source, manuscript)
        if manuscript.suffix.lower() != ".docx":
            raise ValueError("Choose DOCX or Markdown")
        ready = work / "formatted.docx"
        plan = format_doc(manuscript, profile, ready)
        release = work / "release"
        if renderer == "word":
            pdf = finalize(ready, release)
        elif renderer == "office":
            release.mkdir()
            doc = release / "document.docx"
            ready.rename(doc)
            pdf = release / "document.pdf"
            printable = office_print_copy(doc, work / "print.docx", profile)
            convert(printable, pdf, "office")
        else:
            raise ValueError("Profile-based publishing needs word or office")
        report = audit(pdf, profile, images=True, baseline=baseline)
        save(report, release / "review.html")
        receipt = dict(
            source_revision=version,
            profile_revision=profile.revision,
            renderer=renderer,
            changes=plan["changes"],
            audit=summary(report),
        )
        write(release / "receipt.json", json.dumps(receipt, ensure_ascii=False, indent=2))
        if revision(source) != version:
            raise RevisionConflict("Source changed during publishing")
        if folder.exists():
            raise FileExistsError(folder)
        release.rename(folder)
        return receipt
