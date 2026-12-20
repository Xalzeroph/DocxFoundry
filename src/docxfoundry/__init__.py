"""DocxFoundry public API."""

from .document import extract, inspect, plan
from .engine import compile_source, demo, edit, finalize, format_doc, reference
from .pages import audit
from .profile import Profile

__all__ = [
    "Profile",
    "audit",
    "compile_source",
    "demo",
    "edit",
    "extract",
    "finalize",
    "format_doc",
    "inspect",
    "plan",
    "reference",
]
