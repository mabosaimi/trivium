import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Shape(BaseModel):
    """What an app reads and writes. The field names are the contract. Unknown fields pass, for later formats."""

    model_config = ConfigDict(extra="allow")


class Name(Shape):
    name: str
    accept: list[str] = []


class FameParts(Shape):
    views: float
    affinity: float
    home: bool
    raw: float


class Thing(Shape):
    id: str
    kind: str
    category: str
    regions: list[str]
    fame: float
    fame_parts: FameParts
    names: dict[str, Name]


class PoolItem(Shape):
    item: str
    weight: float


class PoolInfo(Shape):
    layer: str
    purpose: str
    items: int


class Manifest(Shape):
    format: Literal[1]
    release: int
    stage: str
    engine: str
    profile: str
    built_at: str
    languages: list[str]
    layers: list[str]
    fame_months: list[str]
    counts: dict[str, int]
    pools: dict[str, PoolInfo]
    content_hash: str


class AnswerRecord(Shape):
    v: Literal[1]
    item: str
    release: int
    session: str
    day: str
    asked: int
    answered: int
    correct: int | None
    shown: list[str] = []
    picks: dict[str, int] = {}
    guesses: list[float] | None = None
    ms: int | None = None
    fun: int = 0
    boring: int = 0
    reports: int = 0
    signals: dict[str, int] = {}


def write_schemas(folder: Path) -> list[Path]:
    """Writes the JSON Schema of each shape an app meets, as `<name>.schema.json`."""
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for model in (Thing, PoolItem, Manifest, AnswerRecord):
        name = re.sub(r"(?<!^)(?=[A-Z])", "-", model.__name__).lower()
        path = folder / f"{name}.schema.json"
        schema = json.dumps(model.model_json_schema(), indent=2, sort_keys=True, ensure_ascii=False)
        path.write_text(schema + "\n", encoding="utf-8")
        written.append(path)
    return written
