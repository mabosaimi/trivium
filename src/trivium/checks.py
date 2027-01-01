from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from importlib import resources

import duckdb

from trivium.pools import POOL
from trivium.profile import Profile
from trivium.state import State, quote
from trivium.things.screening import keywords, load_rules, words

KEPT = 20


@dataclass
class CheckFailure:
    name: str
    rows: list[tuple]


def _table(con: duckdb.DuckDBPyConnection, name: str, columns: dict[str, str], rows: Iterable[tuple]) -> None:
    lists = [list(column) for column in zip(*rows, strict=True)] or [[] for _ in columns]
    shape = ", ".join(f"unnest(cast(? as {kind}[])) as {column}" for column, kind in columns.items())
    con.execute(f"create temp table {name} as select {shape}", lists)


def _words(things: list[tuple]) -> Iterator[tuple[str, str, str]]:
    for thing, names in things:
        for name in (names or {}).values():
            for text in (name["name"], *(name["accept"] or [])) if name else ():
                yield from ((thing, text, word) for word in words(text or ""))


def views(state: State, profile: Profile) -> duckdb.DuckDBPyConnection:
    """A connection on which the checks' tables exist: the things, the pools and what the profile asks of them."""
    # Temporary tables belong to a cursor, so nothing made here outlives it.
    con = state.con.cursor()
    con.execute(f"create temp view things as select * from {state.table('things')}")
    languages = [column[0] for column in con.execute("select names.* from things limit 0").description]
    names = []
    for lang in languages:
        member = '"' + lang.replace('"', '""') + '"'
        names.append(
            f"select id, {quote(lang)} as lang, names.{member}.name as name from things "
            f"where names.{member}.name is not null"
        )
    con.execute(f"create temp view thing_names as {' union all '.join(names)}")
    text = {"id": "VARCHAR", "text": "VARCHAR", "word": "VARCHAR"}
    _table(con, "thing_words", text, _words(con.execute("select id, names from things").fetchall()))
    # A keyword that two rules share is still one keyword.
    found = keywords(load_rules(profile))
    banned = [(keyword, word) for keyword in found for word in words(keyword)]
    _table(con, "banned_words", {"keyword": "VARCHAR", "word": "VARCHAR"}, banned)
    allowed = [(keyword, f"wd:{qid}") for keyword, items in found.items() for qid in sorted(items)]
    _table(con, "allowed_items", {"keyword": "VARCHAR", "id": "VARCHAR"}, allowed)

    items = "select null::VARCHAR as pool, null::VARCHAR as item, null::DOUBLE as weight where false"
    for name in profile.pools:
        # A pool that was never filled reads as empty, which is a fault of its shape.
        items += (
            f" union all select {quote(name)}, item, weight from {state.table(f'pools/{name}', POOL)} as p"
        )
    con.execute(f"create temp view pool_items as {items}")
    shape = {"pool": "VARCHAR", "size": "BIGINT", "min_per_category": "BIGINT", "lang": "VARCHAR"}
    default = profile.audience.languages[0]
    pools = profile.pools.items()
    _table(con, "pool_defs", shape, [(n, p.size, p.min_per_category, p.lang or default) for n, p in pools])
    wanted = [(name, category) for name, pool in pools for category in pool.categories or profile.categories]
    _table(con, "pool_categories", {"pool": "VARCHAR", "category": "VARCHAR"}, wanted)
    _table(con, "profile_categories", {"category": "VARCHAR"}, [(c,) for c in profile.categories])
    _table(con, "profile_languages", {"lang": "VARCHAR"}, [(c,) for c in profile.audience.languages])
    return con


def run_checks(state: State, profile: Profile, layer: str = "things") -> list[CheckFailure]:
    """Runs the layer's SQL files. Each must return no rows: one that does is a failure, with its first rows."""
    folder = resources.files("trivium").joinpath("checks", layer)
    files = [file for file in folder.iterdir() if file.name.endswith(".sql")] if folder.is_dir() else []
    # Without this, a package built without its SQL files would pass every check.
    if not files:
        raise LookupError(f"no checks for the layer: {layer}")
    con = views(state, profile)
    try:
        failures = []
        for file in sorted(files, key=lambda file: file.name):
            rows = con.execute(file.read_text(encoding="utf-8")).fetchmany(KEPT)
            if rows:
                failures.append(CheckFailure(file.name.removesuffix(".sql"), rows))
        return failures
    finally:
        con.close()
