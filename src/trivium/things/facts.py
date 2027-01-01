from collections.abc import Collection, Iterable
from dataclasses import dataclass, field

from trivium.things.text import folded

# How far up "subclass of" a class is followed.
DEPTH = 4


@dataclass
class ThingFacts:
    """One item as later steps read it. `claims` maps a property to (value type, value, rank), current claims only."""

    qid: str
    labels: dict[str, str]
    aliases: dict[str, list[str]]
    claims: dict[str, list[tuple[str, str, str]]]
    descriptions: dict[str, str] = field(default_factory=dict)

    def values(self, prop: str) -> list[str]:
        """The item values of the best rank: the preferred claims if any, else the normal ones."""
        claims = self.claims.get(prop, [])
        best = [claim for claim in claims if claim[2] == "preferred"]
        best = best or [claim for claim in claims if claim[2] == "normal"]
        return [value for value_type, value, _ in best if value_type == "item"]

    def every(self, prop: str) -> list[str]:
        """The item values of every claim that is not deprecated: the rank picks the main one, the others still hold."""
        claims = self.claims.get(prop, [])
        return [value for value_type, value, rank in claims if value_type == "item" and rank != "deprecated"]

    def has(self, prop: str) -> bool:
        """True when a claim that is not deprecated gives a value, known or unknown."""
        claims = self.claims.get(prop, [])
        return any(value_type != "novalue" and rank != "deprecated" for value_type, _, rank in claims)

    @property
    def is_human(self) -> bool:
        return "Q5" in self.values("P31")


class Refs:
    """The refs table in memory: what is known of the items that claims point at."""

    def __init__(self, rows: Iterable[dict]):
        self._rows = {row["qid"]: row for row in rows}
        self._reached: dict[tuple[str, int, bool], dict[str, int]] = {}
        self._phrases: dict[tuple[str, str], list[tuple[str, ...]]] = {}

    def _links(self, qid: str, key: str) -> list[str]:
        return self._rows.get(qid, {}).get(key) or []

    def label(self, qid: str) -> str:
        return self._rows.get(qid, {}).get("label") or qid

    def iso2(self, qid: str) -> str | None:
        return self._rows.get(qid, {}).get("iso2")

    def countries(self, qid: str) -> list[str]:
        return list(self._links(qid, "p17"))

    def phrases(self, qid: str, lang: str) -> list[tuple[str, ...]]:
        """What the item is called in a language, each name as its folded words. A shared name counts in every language."""
        key = (qid, lang)
        if key not in self._phrases:
            names = self._rows.get(qid, {}).get("names") or {}
            found = (tuple(folded(name)) for code in (lang, "mul") for name in names.get(code, []))
            self._phrases[key] = [phrase for phrase in dict.fromkeys(found) if phrase]
        return self._phrases[key]

    def _reach(self, qid: str, depth: int, instance: bool) -> dict[str, int]:
        """Every class the item is or falls under, with the steps to it."""
        key = (qid, depth, instance)
        if key not in self._reached:
            reach: dict[str, int] = {}
            # One optional "instance of" step, then up to `depth` "subclass of" steps.
            kinds = self._links(qid, "p31") if instance else []
            for start, taken in [(qid, 0), *((parent, 1) for parent in kinds)]:
                level = {start}
                for steps in range(taken, taken + depth + 1):
                    for node in level:
                        reach[node] = min(steps, reach.get(node, steps))
                    level = {parent for node in level for parent in self._links(node, "p279")}
            self._reached[key] = reach
        return self._reached[key]

    def distance(
        self,
        qid: str,
        targets: Collection[str],
        depth: int = DEPTH,
        apart: Collection[str] | None = None,
        instance: bool = True,
    ) -> int | None:
        """The steps from the item to the nearest target, 0 for the item itself.

        None when it reaches no target, or reaches a class set apart in fewer steps.
        With `instance` off, what the item is an instance of does not count.
        """
        reach = self._reach(qid, depth, instance)
        steps = min((reach[target] for target in targets if target in reach), default=None)
        away = min((reach[cls] for cls in apart or () if cls in reach), default=None)
        return None if steps is None or (away is not None and away < steps) else steps

    def under(
        self,
        qid: str,
        targets: Collection[str],
        depth: int = DEPTH,
        apart: Collection[str] | None = None,
        instance: bool = True,
    ) -> bool:
        return self.distance(qid, targets, depth, apart, instance) is not None
