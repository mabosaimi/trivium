from collections import Counter
from importlib import resources

import yaml

from trivium.profile import PoolDef, Profile, Purpose
from trivium.state import State

POOL = {"item": "VARCHAR", "weight": "DOUBLE"}


def load_purposes(profile: Profile) -> dict[str, Purpose]:
    """The built-in purposes, then the profile's. One of its own replaces a built-in of that name."""
    text = resources.files("trivium").joinpath("data", "purposes.yaml").read_text(encoding="utf-8")
    built_in = {name: Purpose.model_validate(purpose) for name, purpose in yaml.safe_load(text).items()}
    return {**built_in, **profile.purposes}


def fill_pool(
    things: list[dict], pool: PoolDef, purpose: Purpose, default_lang: str
) -> list[tuple[str, float]]:
    """The pool's items and their weights, heaviest first."""
    lang = pool.lang or default_lang
    missing = [score for score in purpose.weights if things and score not in things[0]]
    if missing:
        raise ValueError(f"the items carry no score named: {', '.join(missing)}")
    # Each entry is (weight negated, ID, category), so sorting puts the heaviest first and equals in order of ID.
    ranked = sorted(
        (
            -round(sum(weight * thing[score] for score, weight in purpose.weights.items()), 6),
            thing["id"],
            thing["category"],
        )
        for thing in things
        if (pool.categories is None or thing["category"] in pool.categories) and thing["names"].get(lang)
    )
    held = Counter(category for _, _, category in ranked)
    over = len(ranked) - pool.size
    chosen = []
    # The lightest go first, and no category is taken below its minimum.
    for entry in reversed(ranked):
        if over > 0 and held[entry[2]] > pool.min_per_category:
            held[entry[2]] -= 1
            over -= 1
        else:
            chosen.append(entry)
    return [(item, -weight) for weight, item, _ in reversed(chosen)]


def build_pools(state: State, profile: Profile) -> dict[str, int]:
    """Fills each pool of the profile from the things table. Returns how many items each holds."""
    purposes = load_purposes(profile)
    unknown = sorted({pool.purpose for pool in profile.pools.values()} - purposes.keys())
    if unknown:
        raise ValueError(f"no purpose named: {', '.join(unknown)}")
    cursor = state.con.execute(f"select * from {state.table('things')}")
    columns = [column[0] for column in cursor.description]
    things = [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]
    counts = {}
    for name, pool in profile.pools.items():
        items = fill_pool(things, pool, purposes[pool.purpose], profile.audience.languages[0])
        rows = ({"item": item, "weight": weight} for item, weight in items)
        counts[name] = state.write(f"pools/{name}", rows, POOL)
    return counts
