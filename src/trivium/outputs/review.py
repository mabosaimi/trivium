import hashlib
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import datetime
from pathlib import Path

from trivium.outputs.release import RELEASES
from trivium.pools import POOL
from trivium.profile import Profile
from trivium.sources.wiki import PAGES
from trivium.state import State
from trivium.things.build import DROPPED

TOP, PER_FIFTH, PHONES_SHOWN, DROPPED_SHOWN, KINDS_SHOWN, POOL_SHOWN = 100, 30, 40, 60, 40, 40


def _cell(value) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _table(header: Sequence[str], rows: Iterable[Sequence]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return [*lines, *("| " + " | ".join(_cell(value) for value in row) + " |" for row in rows), ""]


def _sample(items: list[dict], count: int, key: str = "id") -> list[dict]:
    """The same few every time, and no group's favourites: the first by the hash of the ID, in the order given."""
    chosen = sorted(items, key=lambda item: hashlib.sha256(item[key].encode()).hexdigest())[:count]
    return [item for item in items if item in chosen]


def _rows(state: State, sql: str) -> list[dict]:
    cursor = state.con.execute(sql)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def write_review(state: State, profile: Profile, out: Path, now: datetime) -> Path:
    """Writes one page a person can skim to judge a build: what was kept, what was dropped and why."""
    candidates, dropped = state.table("candidates"), state.table("dropped", DROPPED)
    things = _rows(state, f"select * from {state.table('things')} order by fame desc, id")
    for thing in things:
        named = [name["name"] for name in thing["names"].values() if name]
        thing["name"] = named[0] if named else ""
    (release,) = state.con.execute(f"select max(number) from {state.table('releases', RELEASES)}").fetchone()
    lines = [f"# {profile.name}: review of {now:%Y-%m-%d}", ""]

    counted = state.con.execute(
        f"""
        select 0, 'candidates', count(*), sum(views) from {candidates}
        union all
        select 1, 'kept', count(*), sum(c.views) from {candidates} as c anti join {dropped} as d using (wiki, page_id)
        union all
        select 2, reason, count(*), sum(views) from {dropped} group by reason
        order by 1, 4 desc, 2
        """
    ).fetchall()
    total = counted[0][3] or 1
    summary = (
        (name, f"{pages:,}", f"{views or 0:,.0f}", f"{(views or 0) / total:.1%}")
        for _, name, pages, views in counted
    )
    lines += ["## Summary", "", *_table(["", "pages", "views", "share"], summary)]

    def shown(thing: dict) -> tuple:
        parts = thing["fame_parts"]
        where = " ".join(thing["regions"])
        return (
            thing["name"],
            thing["kind"],
            thing["category"],
            where,
            f"{parts['views']:,.0f}",
            f"{round(parts['affinity'], 2) + 0.0:+.2f}",
            "yes" * parts["home"],
        )

    header = ["name", "kind", "category", "regions", "views", "affinity", "home"]
    top = ((rank, *shown(thing)) for rank, thing in enumerate(things[:TOP], start=1))
    lines += [f"## Top {TOP}", "", *_table(["rank", *header], top)]

    lines += ["## By category", ""]
    for category in profile.categories:
        group = [thing for thing in things if thing["category"] == category]
        if not group:
            continue
        fifth = -(-len(group) // 5)
        lines += [f"### {category} ({len(group):,})", "", "Best known", ""]
        lines += _table(header, map(shown, _sample(group[:fifth], PER_FIFTH)))
        least = group[max(fifth, len(group) - fifth) :]
        if least:
            lines += ["Least known", "", *_table(header, map(shown, _sample(least, PER_FIFTH)))]

    by_id = {thing["id"]: thing for thing in things}
    phones = state.con.execute(
        f"""
        select 'wd:' || p.qid, max_by(c.mobile, c.views) as share
        from {candidates} as c anti join {dropped} as d using (wiki, page_id)
        join {state.table("pages", PAGES)} as p using (wiki, page_id)
        group by p.qid order by share desc, max(c.views) desc, p.qid limit {PHONES_SHOWN}
        """
    ).fetchall()
    rows = (
        (
            by_id[item]["name"],
            by_id[item]["category"],
            f"{share:.0%}",
            f"{by_id[item]['fame_parts']['views']:,.0f}",
        )
        for item, share in phones
        if item in by_id
    )
    lines += [
        "## Most read on phones",
        "",
        "A page read almost only on phones is often an adult search. The kept things with the largest share:",
        "",
        *_table(["name", "category", "mobile", "views"], rows),
    ]

    most = state.con.execute(
        f"select title, reason, detail, views from {dropped} order by views desc, wiki, page_id limit {DROPPED_SHOWN}"
    ).fetchall()
    rows = ((title, reason, detail, f"{views:,.0f}") for title, reason, detail, views in most)
    lines += ["## Dropped", "", *_table(["title", "reason", "detail", "views"], rows)]

    kinds = state.con.execute(
        f"""
        select detail, count(*), sum(views), list(title order by views desc, title)[:2]
        from {dropped} where reason = 'unmapped-kind'
        group by detail order by 3 desc, 1 limit {KINDS_SHOWN}
        """
    ).fetchall()
    rows = (
        (detail or "(no class)", f"{pages:,}", f"{views:,.0f}", ", ".join(titles))
        for detail, pages, views, titles in kinds
    )
    lines += ["## Kinds to map next", "", *_table(["class", "pages", "views", "examples"], rows)]

    lines += ["## Pools", ""]
    for name, pool in profile.pools.items():
        held = _rows(
            state,
            f"select item, weight from {state.table(f'pools/{name}', POOL)} as p order by weight desc, item",
        )
        per = Counter(by_id[row["item"]]["category"] for row in held if row["item"] in by_id)
        spread = ", ".join(f"{category} {count:,}" for category, count in sorted(per.items()))
        lines += [f"### {name}", "", f"{len(held):,} items of {pool.size:,}. By category: {spread}.", ""]
        rows = (
            (by_id[row["item"]]["name"], by_id[row["item"]]["category"], f"{row['weight']:.3f}")
            for row in _sample(held, POOL_SHOWN, key="item")
            if row["item"] in by_id
        )
        lines += _table(["name", "category", "weight"], rows)

    out.mkdir(parents=True, exist_ok=True)
    path = out / f"review-{release or 0:04d}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
