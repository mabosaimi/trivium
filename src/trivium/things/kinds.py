from collections import Counter
from collections.abc import Collection, Sequence
from importlib import resources
from typing import NamedTuple

import yaml

from trivium.profile import KindRow, Profile
from trivium.things.facts import DEPTH, Refs, ThingFacts
from trivium.things.text import folded

SEASON_OF = "P3450"
PART_OF = "P361"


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
    if unknown := sorted(set(profile.mapping) - {row.kind for row in rows}):
        raise ValueError(f"mapping names no kind: {', '.join(unknown)}")
    return rows, set(data["internal"])


def _steps(row: KindRow) -> int:
    return DEPTH if row.steps is None else row.steps


def _nearest(job: str, rows: list[KindRow], refs: Refs) -> list[int]:
    """The places in the table of the rows nearest to an occupation or a position: one row, or several equally near."""
    steps = {
        order: found
        for order, row in enumerate(rows)
        if (found := refs.distance(job, row.occupations, _steps(row), row.except_)) is not None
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


def _named_at(phrases: list[tuple[str, ...]], text: tuple[str, ...]) -> int | None:
    """The word of the text at which the first of the names starts. None when it holds none of them."""
    starts = (
        start
        for phrase in phrases
        for start in range(len(text) - len(phrase) + 1)
        if text[start : start + len(phrase)] == phrase
    )
    return min(starts, default=None)


def _said(
    thing: ThingFacts,
    covered: Counter[int],
    near: dict[str, list[int]],
    rows: list[KindRow],
    refs: Refs,
    languages: Sequence[str],
) -> KindRow | None:
    """The covered row the description names first, in the first language whose description names one."""
    for lang in languages:
        text = tuple(folded(thing.descriptions.get(lang, "")))
        named = []
        for order, count in covered.items():
            # An occupation as near to two rows lends its name to neither: their own names tell them apart.
            own = [value for value, nearest in near.items() if nearest == [order]]
            phrases = [
                phrase for qid in [*rows[order].occupations, *own] for phrase in refs.phrases(qid, lang)
            ]
            if (place := _named_at(phrases, text)) is not None:
                # Two rows named at one place go by what they cover, then by their order.
                named.append((place, -count, order))
        if named:
            return rows[min(named)[2]]
    return None


def _of_person(
    thing: ThingFacts, rows: list[KindRow], refs: Refs, languages: Sequence[str]
) -> tuple[KindRow | None, list[str]]:
    """A person's row, and the occupations or positions it was looked for in."""
    jobs, posts = (list(dict.fromkeys(thing.values(prop))) for prop in ("P106", "P39"))
    near = {value: _nearest(value, rows, refs) for value in [*jobs, *posts]}
    # Positions sort only a person no occupation does: a general who governed a province is no politician.
    held = jobs if any(near[job] for job in jobs) else posts
    covered = Counter(order for value in held for order in near[value])
    if not covered:
        # Of many companions of the Prophet Wikidata says that they were one, and no more. A group counts by its
        # own ID: what things are part of is not among the refs, so a climb up the classes would go by chance.
        groups = set(thing.values(PART_OF))
        return next((row for row in rows if groups.intersection(row.part_of)), None), jobs or posts
    ranked = covered.most_common(2)
    ahead = ranked and (len(ranked) == 1 or ranked[0][1] > ranked[1][1])
    if ahead and not rows[ranked[0][0]].group:
        # A footballer, cleric or politician by most of what the person did stays one whatever the description says.
        return rows[ranked[0][0]], jobs or posts
    return _said(thing, covered, near, rows, refs, languages) or _by_count(covered, rows), jobs or posts


def _of_thing(values: list[str], rows: list[KindRow], refs: Refs, instance: bool) -> KindRow | None:
    """The row with the class nearest to any of the values, the earlier row among equals."""
    near = [
        (steps, order)
        for order, row in enumerate(rows)
        for value in values
        if (steps := refs.distance(value, row.classes, _steps(row), row.except_, instance=instance))
        is not None
    ]
    return rows[min(near)[1]] if near else None


def _finer(row: KindRow, than: KindRow, refs: Refs) -> bool:
    """True when a class of the row is a kind of one of the other's."""
    return any(refs.under(cls, than.classes, instance=False) for cls in row.classes)


def classify(
    thing: ThingFacts,
    rows: list[KindRow],
    internal: set[str],
    refs: Refs,
    categories: Collection[str],
    languages: Sequence[str],
) -> Kept | Dropped:
    """A person's kind comes from the occupations and the description, anything else's from what it is an instance of."""
    classes = thing.values("P31")
    # A class is followed up "subclass of" alone. What it is an instance of says nothing of its members:
    # to Wikidata a future event is a reason to deprecate a claim, and such reasons are internal entities.
    # And a claim may name no class at all, such as one television series.
    if any(refs.under(cls, internal, instance=False) for cls in classes):
        return Dropped("internal")
    if thing.is_human:
        row, named = _of_person(thing, rows, refs, languages)
    else:
        named = classes
        row = _of_thing(classes, rows, refs, instance=False)
        # What a thing is a season of makes its kind finer, never another. To Wikidata a season of the Premier
        # League is a sports season and nothing of football, and MotoGP is a sports discipline too.
        league = _of_thing(thing.values(SEASON_OF), rows, refs, instance=True)
        if league and (row is None or _finer(league, row, refs)):
            row = league
    if row is None:
        return Dropped("unmapped-kind", refs.label(named[0]) if named else "")
    if row.category not in categories:
        return Dropped("category-not-listed", row.category)
    return Kept(row.kind, row.category)
