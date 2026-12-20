"""Shared, unit-explicit layout policy for templates, editors and rendered pages."""

import json
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

MM = Annotated[float, Field(ge=0, allow_inf_nan=False)]
PositiveInt = Annotated[int, Field(ge=1)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Layout(Model):
    width: MM = 210
    height: MM = 297
    top: MM = 25
    bottom: MM = 25
    left: MM = 25
    right: MM = 25
    gutter: MM = 0
    binding: Literal["left", "mirror"] = "left"

    @model_validator(mode="after")
    def space(self) -> Self:
        if self.width <= self.left + self.right + self.gutter or self.height <= self.top + self.bottom:
            raise ValueError("Margins leave no writing area")
        return self

    def origin(self, page: int) -> float:
        return self.right if self.binding == "mirror" and page % 2 == 0 else self.left + self.gutter


class Typography(Model):
    latin: str | None = None
    east_asia: str | None = None
    size_pt: float | None = Field(None, gt=0)
    line_pt: float | None = Field(None, gt=0)
    bold: bool | None = None


class RunningHead(Model):
    odd: str
    even: str
    from_section: PositiveInt = 1
    from_page: PositiveInt = 1
    size_pt: float = Field(9, gt=0)
    font: str = "Times New Roman"
    east_asia: str = "宋体"

    @model_validator(mode="after")
    def plain(self) -> Self:
        if any(ch in s for s in (self.odd, self.even) for ch in '"\\\r\n{}'):
            raise ValueError("Only plain running titles are supported")
        return self


class Profile(Model):
    schema_version: Literal[1] = 1
    name: str = "Document"
    page_mm: Layout = Field(default_factory=Layout)
    section_mm: dict[PositiveInt, Layout] = Field(default_factory=dict)
    styles: dict[str, Typography] = Field(default_factory=dict)
    headers: RunningHead | None = None
    # Physical PDF page numbers, separate from Word's displayed numbers.
    body_page: PositiveInt = 1
    page_sections: dict[PositiveInt, PositiveInt] = Field(default_factory=dict)
    anchor: Literal["none", "first", "leftmost"] = "none"
    folio: str | None = None
    tolerance_mm: MM = 0.5
    check_bounds: bool = True
    evidence: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def check(self) -> Self:
        if any(x.binding != self.page_mm.binding for x in self.section_mm.values()):
            raise ValueError("Word mirror margins apply to the whole document")
        if self.folio is not None and "{n}" not in self.folio:
            raise ValueError("Use {n} in the page number pattern")
        return self

    @property
    def revision(self) -> str:
        serialized = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return sha256(serialized.encode()).hexdigest()

    def layout(self, section: int) -> Layout:
        return self.section_mm.get(section, self.page_mm)

    @classmethod
    def load(cls, path: Path) -> Self:
        raw = path.read_text(encoding="utf-8-sig")
        return cls.model_validate(
            json.loads(raw) if path.suffix.lower() == ".json" else yaml.safe_load(raw)
        )

    def dump(self, path: Path) -> None:
        obj = self.model_dump(mode="json", exclude_none=True)
        write(
            path,
            json.dumps(obj, ensure_ascii=False, indent=2)
            if path.suffix.lower() == ".json"
            else yaml.safe_dump(obj, allow_unicode=True, sort_keys=False),
        )


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as f:
        f.write(content + "\n")
