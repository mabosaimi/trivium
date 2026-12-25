import re

from trivium.outputs.release import RELEASED, RELEASES
from trivium.pools import POOL
from trivium.sources.pageviews import MONTHS, VIEWS
from trivium.sources.qrank import META, QRANK
from trivium.sources.wiki import PAGES
from trivium.sources.wikidata import CLAIMS, ENTITIES, REFS
from trivium.state import RUNS, State
from trivium.things.build import CANDIDATES, DROPPED, thing_columns

# Every table of the state and its columns. Only the names are compared, so `things` goes without its languages.
TABLES = {
    "pageviews/<wiki>/<month>": VIEWS,
    "pageview_months": MONTHS,
    "qrank": QRANK,
    "qrank_meta": META,
    "candidates": CANDIDATES,
    "pages": PAGES,
    "entities": ENTITIES,
    "claims": CLAIMS,
    "refs": REFS,
    "things": thing_columns([]),
    "dropped": DROPPED,
    "runs": RUNS,
    "pools/<name>": POOL,
    "releases": RELEASES,
    "released_things": RELEASED,
}
# The release count and what the last release held: no run builds these again.
RECORDS = ("releases", "released_things")
# What says a table is up to date goes when the table goes, or the next run would not fetch the table again.
VOUCHED_BY = {"pageviews/<wiki>/<month>": "pageview_months", "claims": "entities"}


class OldState(Exception):
    """A stored table lacks a column this version reads: an older version wrote it."""


def _table(name: str) -> str | None:
    """The table a stored file is one of, as TABLES names it."""
    return next((table for table in TABLES if re.fullmatch(re.sub("<[a-z]+>", "[^/]+", table), name)), None)


def refuse_old(state: State) -> None:
    """Raises when a stored table lacks a column, and names what to delete for the next run to build again."""
    lacking: dict[str, list[str]] = {}
    for file in sorted(state.root.rglob("*.parquet")):
        name = file.relative_to(state.root).with_suffix("").as_posix()
        if (table := _table(name)) is None:
            continue
        held = state.columns(name)
        if missing := [column for column in TABLES[table] if column not in held]:
            lacking.setdefault(table, missing)
    if not lacking:
        return
    old = "; ".join(f"{table} lacks {', '.join(lacking[table])}" for table in TABLES if table in lacking)
    said = f"an older version wrote part of the state, without columns this one reads: {old}"
    if any(table in RECORDS for table in lacking):
        raise OldState(f"{said}. The release count is among them, and no run builds it again")
    gone = dict.fromkeys(
        name for table in TABLES if table in lacking for name in (table, VOUCHED_BY.get(table))
    )
    files = ", ".join(
        f"`{name.partition('<')[0] if '<' in name else name + '.parquet'}`" for name in gone if name
    )
    raise OldState(f"{said}. Delete {files} from {state.root} and run again")
