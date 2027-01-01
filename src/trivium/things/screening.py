from collections.abc import Iterable, Iterator, Sequence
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


def _spoken(cond: Condition, languages: Sequence[str], rule: str) -> Condition:
    """The condition with its keywords by language cut down to one list, those of these languages."""
    changed: dict = {}
    if isinstance(cond.keywords, dict):
        # Without a list the names in that language would go unread, and nothing would say so.
        if missing := [lang for lang in languages if lang not in cond.keywords]:
            raise ValueError(f"exclusion rule {rule} has no keywords for: {', '.join(missing)}")
        changed["keywords"] = list(dict.fromkeys(word for lang in languages for word in cond.keywords[lang]))
    for group in ("any", "all"):
        if (parts := getattr(cond, group)) is not None:
            changed[group] = [_spoken(part, languages, rule) for part in parts]
    return cond.model_copy(update=changed)


def load_rules(profile: Profile) -> dict[str, Condition]:
    """The rules the profile excludes by, in its order. A rule of its own replaces a built-in one of that name."""
    text = resources.files("trivium").joinpath("data", "exclusions.yaml").read_text(encoding="utf-8")
    known = {name: Condition.model_validate(rule) for name, rule in yaml.safe_load(text).items()}
    known.update(profile.exclusions)
    unknown = [name for name in profile.exclude if name not in known]
    if unknown:
        raise ValueError(f"no exclusion rule named: {', '.join(unknown)}")
    return {name: _spoken(known[name], profile.audience.languages, name) for name in profile.exclude}


def _listed(cond: Condition) -> list[str]:
    if isinstance(cond.keywords, dict):
        # The language codes would be taken for the keywords.
        raise TypeError("keywords by language are cut down to a profile's languages by load_rules")
    return cond.keywords or []


def _properties(cond: Condition) -> set[str]:
    parts = [*(cond.any or []), *(cond.all or [])]
    return set().union({cond.property} if cond.property else set(), *map(_properties, parts))


def rule_properties(rules: dict[str, Condition]) -> set[str]:
    """Every property the rules name."""
    return set().union(*map(_properties, rules.values()))


def _alone(cond: Condition, allowed: frozenset[str] = frozenset()) -> Iterator[tuple[str, frozenset[str]]]:
    allowed |= frozenset(cond.allow or [])
    yield from ((keyword, allowed) for keyword in _listed(cond))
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
        wanted = [found for keyword in _listed(cond) if (found := words(keyword))]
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
