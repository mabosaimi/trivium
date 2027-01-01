from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


# A wiki as the page view files name it. The name becomes a host, so nothing else is taken.
Wiki = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]+\.wikipedia$")]


class Audience(Model):
    languages: list[str] = Field(min_length=1)
    wikis: list[Wiki] = Field(min_length=1)
    home: list[str] = []


class FameSettings(Model):
    months: int = 12
    monthly_keep: int = 200_000
    total_tolerance: float = 0.005
    w_affinity: float = 0.25
    w_home: float = 0.5
    affinity_clamp: float = 3.0
    # A page with a smaller share of its views from phones is taken to be read by programs.
    min_mobile_share: float = Field(0.05, ge=0, le=1)


class ThingsSettings(Model):
    keep: int = 20_000
    candidates: int = 60_000


class KindRow(Model):
    kind: str
    category: str
    classes: list[str] = []
    occupations: list[str] = []
    # Groups a person is part of. One sorts only a person whom no occupation and no position does.
    part_of: list[str] = []
    # Classes that take a value back out of the row, when they are nearer to the value than the row is.
    except_: list[str] | None = Field(None, alias="except")
    # How far up "subclass of" the row reaches, four steps when not given. 0 takes only what names one of its own.
    steps: int | None = Field(None, ge=0)
    group: str | None = None


class Condition(Model):
    property: str | None = None
    under: list[str] | None = None
    # Classes that take a value back out of `under`: the class tree files things in places a rule does not mean.
    except_: list[str] | None = Field(None, alias="except")
    present: bool | None = None
    living: bool | None = None
    # As one list, or a list for each language: a profile then gets those of its languages.
    keywords: list[str] | dict[str, list[str]] | None = None
    items: list[str] | None = None
    # The share of the thing's views that came from phones is this or more.
    min_mobile_share: float | None = Field(None, ge=0, le=1)
    # Whether the thing belongs to one of the audience's home countries.
    home: bool | None = None
    any: list[Condition] | None = None
    all: list[Condition] | None = None
    # Items the condition never matches, whatever its form: a word takes a Super Bowl numbered XXX too.
    allow: list[str] | None = None

    @model_validator(mode="after")
    def _one_form(self) -> Condition:
        on_property = self.property is not None or self.under is not None or self.present is not None
        others = [
            self.living,
            self.keywords,
            self.items,
            self.min_mobile_share,
            self.home,
            self.any,
            self.all,
        ]
        if on_property + sum(v is not None for v in others) != 1:
            raise ValueError(
                "a condition takes exactly one of: "
                "property, living, keywords, items, min_mobile_share, home, any, all"
            )
        if on_property and (self.property is None or (self.under is None) == (self.present is None)):
            raise ValueError("a property condition needs the property and either `under` or `present`")
        if self.except_ is not None and self.under is None:
            raise ValueError("`except` goes with `under`")
        return self


class Purpose(Model):
    weights: dict[str, float]


class PoolDef(Model):
    layer: Literal["things"]
    purpose: str
    size: int
    categories: list[str] | None = None
    min_per_category: int = 0
    lang: str | None = None


class Profile(Model):
    name: str
    audience: Audience
    categories: list[str]
    mapping: dict[str, str] = {}
    kinds: list[KindRow] = []
    exclude: list[str] = ["adult"]
    exclusions: dict[str, Condition] = {}
    fame: FameSettings = FameSettings()
    things: ThingsSettings = ThingsSettings()
    pools: dict[str, PoolDef] = {}
    purposes: dict[str, Purpose] = {}

    @model_validator(mode="after")
    def _pools_fit(self) -> Profile:
        for name, pool in self.pools.items():
            unknown = [c for c in pool.categories or [] if c not in self.categories]
            if unknown:
                raise ValueError(f"pool {name}: categories not in the profile: {', '.join(unknown)}")
            count = len(pool.categories or self.categories)
            if pool.min_per_category * count > pool.size:
                raise ValueError(
                    f"pool {name}: {count} categories at {pool.min_per_category} each do not fit in {pool.size}"
                )
        return self


def load_profile(path: Path) -> Profile:
    return Profile.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
