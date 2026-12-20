"""Portable inspection report. No remote assets or network calls."""

import json
from pathlib import Path

from .profile import write


def save(report: dict, dest: Path):
    data = json.dumps(report, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    template = Path(__file__).with_name("assets").joinpath("review.html").read_text(encoding="utf8")
    write(dest, template.replace("@@DATA@@", data))
