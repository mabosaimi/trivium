import unicodedata
from collections.abc import Iterable
from importlib import resources

import yaml

from trivium.profile import Condition, Profile
from trivium.things.facts import Refs, ThingFacts

TATWEEL = "ـ"
# Arabic letters typed one for another.
SAME_LETTER = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه"})


def words(text: str) -> set[str]:
    """A text's words, folded so that case, width, vowel marks, stretching and letter variants make no difference."""
    folded = unicodedata.normalize("NFKC", text).casefold().translate(SAME_LETTER)
    kept = (ch for ch in folded if ch != TATWEEL and not unicodedata.category(ch).startswith("M"))
    return set("".join(ch if ch.isalnum() else " " for ch in kept).split())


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


def _alone(cond: Condition) -> list[str]:
    return [*(cond.keywords or []), *(keyword for part in cond.any or [] for keyword in _alone(part))]


def keywords(rules: dict[str, Condition]) -> list[str]:
    """Every keyword that excludes a thing by itself. One inside an `all` needs the other parts too."""
    return [keyword for rule in rules.values() for keyword in _alone(rule)]


def _under(value: str, cond: Condition, refs: Refs) -> bool:
    """True when the value falls under the condition's classes and no exception is nearer to it."""
    steps = refs.distance(value, cond.under)
    away = refs.distance(value, cond.except_) if cond.except_ else None
    return steps is not None and (away is None or steps <= away)


def _matches(cond: Condition, thing: ThingFacts, seen: list[set[str]], refs: Refs) -> bool:
    if cond.any is not None:
        return any(_matches(part, thing, seen, refs) for part in cond.any)
    if cond.all is not None:
        return all(_matches(part, thing, seen, refs) for part in cond.all)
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
    return any(_under(value, cond, refs) for value in thing.values(cond.property))


def matches(cond: Condition, thing: ThingFacts, texts: Iterable[str], refs: Refs) -> bool:
    return _matches(cond, thing, [words(text) for text in texts], refs)


def excluded_by(
    thing: ThingFacts, texts: Iterable[str], rules: dict[str, Condition], refs: Refs
) -> str | None:
    """The first rule that matches, or None."""
    seen = [words(text) for text in texts]
    return next((name for name, rule in rules.items() if _matches(rule, thing, seen, refs)), None)
