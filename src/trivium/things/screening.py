from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from importlib import resources

import yaml

from trivium.profile import Condition, Profile
from trivium.things.facts import Refs, ThingFacts
from trivium.things.text import folded


@dataclass(frozen=True)
class Signals:
    """What a rule may read of a thing beside its facts and its names."""

    # The share of its views that came from phones.
    mobile: float = 0.0
    # Whether it belongs to one of the audience's home countries.
    home: bool = False


def words(text: str) -> set[str]:
    """A text's words, folded."""
    return set(folded(text))


def load_rules(profile: Profile) -> dict[str, Condition]:
    """The rules the profile excludes by, in its order. A rule of its own replaces a built-in one of that name."""
    text = resources.files("trivium").joinpath("data", "exclusions.yaml").read_text(encoding="utf-8")
    known = {name: Condition.model_validate(rule) for name, rule in yaml.safe_load(text).items()}
    known.update(profile.exclusions)
    unknown = [name for name in profile.exclude if name not in known]
    if unknown:
        raise ValueError(f"no exclusion rule named: {', '.join(unknown)}")
    return {name: known[name] for name in profile.exclude}


def _properties(cond: Condition) -> set[str]:
    parts = [*(cond.any or []), *(cond.all or [])]
    return set().union({cond.property} if cond.property else set(), *map(_properties, parts))


def rule_properties(rules: dict[str, Condition]) -> set[str]:
    """Every property the rules name."""
    return set().union(*map(_properties, rules.values()))


def _alone(cond: Condition, allowed: frozenset[str] = frozenset()) -> Iterator[tuple[str, frozenset[str]]]:
    allowed |= frozenset(cond.allow or [])
    yield from ((keyword, allowed) for keyword in cond.keywords or [])
    for part in cond.any or []:
        yield from _alone(part, allowed)


def keywords(rules: dict[str, Condition]) -> dict[str, frozenset[str]]:
    """Every keyword that excludes a thing by itself, with the items it lets through.

    One inside an `all` needs the other parts too. A keyword of two rules lets through what both allow.
    """
    found: dict[str, frozenset[str]] = {}
    for rule in rules.values():
        for keyword, allowed in _alone(rule):
            found[keyword] = found.get(keyword, allowed) & allowed
    return found


def _matches(cond: Condition, thing: ThingFacts, seen: list[set[str]], refs: Refs, signals: Signals) -> bool:
    if thing.qid in (cond.allow or ()):
        return False
    if cond.any is not None:
        return any(_matches(part, thing, seen, refs, signals) for part in cond.any)
    if cond.all is not None:
        return all(_matches(part, thing, seen, refs, signals) for part in cond.all)
    if cond.min_mobile_share is not None:
        return signals.mobile >= cond.min_mobile_share
    if cond.home is not None:
        return signals.home == cond.home
    if cond.keywords is not None:
        # A keyword with no word in it would be part of every text.
        wanted = [found for keyword in cond.keywords if (found := words(keyword))]
        return any(keyword <= text for keyword in wanted for text in seen)
    if cond.items is not None:
        return thing.qid in cond.items
    if cond.living is not None:
        return thing.is_human and thing.has("P570") != cond.living
    if cond.present is not None:
        return thing.has(cond.property) == cond.present
    return any(refs.under(value, cond.under, apart=cond.except_) for value in thing.every(cond.property))


def matches(
    cond: Condition, thing: ThingFacts, texts: Iterable[str], refs: Refs, signals: Signals = Signals()
) -> bool:
    return _matches(cond, thing, [words(text) for text in texts], refs, signals)


def excluded_by(
    thing: ThingFacts,
    texts: Iterable[str],
    rules: dict[str, Condition],
    refs: Refs,
    signals: Signals = Signals(),
) -> str | None:
    """The first rule that matches, or None."""
    seen = [words(text) for text in texts]
    return next((name for name, rule in rules.items() if _matches(rule, thing, seen, refs, signals)), None)
