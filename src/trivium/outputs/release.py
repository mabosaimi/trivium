import gzip
import hashlib
import json
import shutil
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from trivium import __version__
from trivium.checks import CheckFailure, run_checks
from trivium.contract import Manifest, PoolInfo, PoolItem, Thing
from trivium.profile import Profile
from trivium.state import State, quote, stamp
from trivium.things.build import stored_months

RELEASES = {"number": "INTEGER", "built_at": "VARCHAR", "content_hash": "VARCHAR", "things": "BIGINT"}
RELEASED = {"id": "VARCHAR", "row_hash": "VARCHAR"}
CREDITS = [
    {"source": "Wikidata", "licence": "CC0-1.0", "url": "https://www.wikidata.org/"},
    {
        "source": "Wikimedia page views",
        "licence": "CC0-1.0",
        "url": "https://dumps.wikimedia.org/other/pageview_complete/readme.html",
    },
    {"source": "QRank", "licence": "CC0-1.0", "url": "https://github.com/brawer/wikidata-qrank"},
    {
        "source": "Wikipedia page titles",
        "licence": "titles only, no article text",
        "url": "https://www.wikipedia.org/",
    },
]
THINGS_ORDER = "order by fame desc, id"
POOL_ORDER = "order by weight desc, item"


class ChecksFailed(Exception):
    def __init__(self, failures: list[CheckFailure]):
        super().__init__(f"{len(failures)} check{'s' * (len(failures) != 1)} failed")
        self.failures = failures


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _lines(rows: Iterable) -> list[bytes]:
    return [(_json(row.model_dump()) + "\n").encode() for row in rows]


def _gzip(path: Path, lines: list[bytes]) -> None:
    # No time and no file name inside, so the same lines always give the same bytes.
    with path.open("wb") as out, gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as packed:
        packed.writelines(lines)


def _rows(state: State, sql: str) -> list[dict]:
    cursor = state.con.execute(sql)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def write_release(state: State, profile: Profile, out: Path, now: datetime) -> Path | None:
    """Writes the next numbered release folder. Returns it, or None when nothing changed since the last one."""
    failures = run_checks(state, profile)
    if failures:
        raise ChecksFailed(failures)
    things = [
        Thing.model_validate({**row, "names": {lang: name for lang, name in row["names"].items() if name}})
        for row in _rows(state, f"select * from {state.table('things')} {THINGS_ORDER}")
    ]
    thing_lines = _lines(things)
    pools = {
        name: _lines(
            PoolItem.model_validate(row)
            for row in _rows(state, f"select item, weight from {state.table(f'pools/{name}')} {POOL_ORDER}")
        )
        for name in sorted(profile.pools)
    }
    content = hashlib.sha256(b"".join(thing_lines))
    for name, lines in pools.items():
        # The name is hashed too: a renamed pool is a change an app must see.
        content.update(f"pool {name}\n".encode() + b"".join(lines))
    content_hash = f"sha256:{content.hexdigest()}"

    last = state.con.execute(
        f"select number, content_hash from {state.table('releases', RELEASES)} order by number desc limit 1"
    ).fetchone()
    previous, last_hash = last or (0, None)
    if content_hash == last_hash:
        return None
    folder = out / f"release-{previous + 1:04d}"
    if folder.exists():
        raise FileExistsError(f"{folder} is already there, and a release is never written over")
    partial = folder.with_name(folder.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    (partial / "pools").mkdir(parents=True)

    _gzip(partial / "things.jsonl.gz", thing_lines)
    copy = "copy (select * from {} {}) to {} (format parquet)"
    state.con.execute(
        copy.format(state.table("things"), THINGS_ORDER, quote(str(partial / "things.parquet")))
    )
    for name, lines in pools.items():
        _gzip(partial / "pools" / f"{name}.jsonl.gz", lines)
        target = quote(str(partial / "pools" / f"{name}.parquet"))
        state.con.execute(copy.format(state.table(f"pools/{name}"), POOL_ORDER, target))

    hashes = {
        thing.id: hashlib.sha256(line).hexdigest() for thing, line in zip(things, thing_lines, strict=True)
    }
    before = dict(
        state.con.execute(f"select id, row_hash from {state.table('released_things', RELEASED)}").fetchall()
    )
    changes = {
        "previous": previous,
        "added": sorted(hashes.keys() - before.keys()),
        "changed": sorted(thing for thing in hashes.keys() & before.keys() if hashes[thing] != before[thing]),
        "removed": sorted(before.keys() - hashes.keys()),
    }
    manifest = Manifest(
        format=1,
        release=previous + 1,
        stage="early",
        engine=__version__,
        profile=profile.name,
        built_at=stamp(now),
        languages=profile.audience.languages,
        layers=["things"],
        fame_months=stored_months(state, profile),
        counts={"things": len(things)},
        pools={
            name: PoolInfo(
                layer=profile.pools[name].layer, purpose=profile.pools[name].purpose, items=len(lines)
            )
            for name, lines in pools.items()
        },
        content_hash=content_hash,
    )
    for name, value in (("manifest", manifest.model_dump()), ("credits", CREDITS), ("changes", changes)):
        (partial / f"{name}.json").write_text(_json(value) + "\n", encoding="utf-8")
    partial.rename(folder)

    row = {
        "number": previous + 1,
        "built_at": stamp(now),
        "content_hash": content_hash,
        "things": len(things),
    }
    state.merge("releases", [row], RELEASES, ["number"])
    state.write(
        "released_things",
        [{"id": thing, "row_hash": row_hash} for thing, row_hash in hashes.items()],
        RELEASED,
    )
    return folder
