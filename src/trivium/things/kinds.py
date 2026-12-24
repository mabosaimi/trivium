from collections import Counter
from collections.abc import Collection
from importlib import resources
from typing import NamedTuple

import yaml

from trivium.profile import KindRow, Profile
from trivium.things.facts import Refs, ThingFacts


class Kept(NamedTuple):
    kind: str
    category: str


class Dropped(NamedTuple):
    reason: str
    detail: str = ""


def load_kinds(profile: Profile) -> tuple[list[KindRow], set[str]]:
    """The kind rows in priority order, the profile's own first, and the classes that mark an internal page."""
    text = resources.files("trivium").joinpath("data", "kinds.yaml").read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    built_in = [KindRow(**row) for row in [*data["people"], *data["things"]]]
    rows = [
        row.model_copy(update={"category": profile.mapping.get(row.kind, row.category)})
        for row in [*profile.kinds, *built_in]
    ]
    return rows, set(data["internal"])


def _nearest(job: str, rows: list[KindRow], refs: Refs) -> list[int]:
    """The places in the table of the rows nearest to an occupation: one row, or several equally near."""
    steps = {
        order: found
        for order, row in enumerate(rows)
        if (found := refs.distance(job, row.occupations, apart=row.except_)) is not None
    }
    return [order for order, found in steps.items() if found == min(steps.values())]


def _by_count(covered: Counter[int], rows: list[KindRow]) -> KindRow | None:
    """The first row that covers an occupation, or of a group the row that covers most."""
    if not covered:
        return None
    first = rows[min(covered)]
    if not first.group:
        return first
    # Rows in a group compete: the one covering most of the occupations wins, the earlier among equals.
    rivals = [order for order in covered if rows[order].group == first.group]
    return rows[max(rivals, key=lambda order: (covered[order], -order))]


def classify(
    thing: ThingFacts, rows: list[KindRow], internal: set[str], refs: Refs, categories: Collection[str]
) -> Kept | Dropped:
    """A person's kind comes from the occupations, anything else's from what it is an instance of."""
    classes = thing.values("P31")
    if any(refs.under(cls, internal) for cls in classes):
        return Dropped("internal")
    if thing.is_human:
        named = list(dict.fromkeys(thing.values("P106")))
        row = _by_count(Counter(order for job in named for order in _nearest(job, rows, refs)), rows)
    else:
        named = classes
        near = [
            (steps, order)
            for order, row in enumerate(rows)
            for cls in classes
            if (steps := refs.distance(cls, row.classes, apart=row.except_)) is not None
        ]
        # The nearest class wins, and the earlier row among equals.
        row = rows[min(near)[1]] if near else None
    if row is None:
        return Dropped("unmapped-kind", refs.label(named[0]) if named else "")
    if row.category not in categories:
        return Dropped("category-not-listed", row.category)
    return Kept(row.kind, row.category)
