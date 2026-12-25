import bz2
import itertools
import logging
import shutil
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from http import HTTPStatus

import httpx

from trivium.http import Http, HttpError
from trivium.state import State, quote

DUMPS = "https://dumps.wikimedia.org"
DUMP_PATH = "/other/pageview_complete/monthly/{y}/{y}-{m}/pageviews-{y}{m}-user.bz2"
TOTAL_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/aggregate/{wiki}/all-access/user/monthly/"
    "{y}{m}0100/{ny}{nm}0100"
)
DOWNLOADS = 3
# `mobile` is the part of `views` that came from the mobile site and the apps.
VIEWS = {"page_id": "BIGINT", "views": "BIGINT", "title": "VARCHAR", "mobile": "BIGINT"}
# The month being read, as a folder of pieces. It is gone once the month is stored.
READING = "reading"
# Rows in a piece. Each piece is text on disk before it is a table, and a big wiki's month is gigabytes of it.
PIECE = 2_000_000
STAGED = {
    "wiki": "VARCHAR",
    "page_id": "BIGINT",
    "title": "VARCHAR",
    "views": "BIGINT",
    "mobile": "BIGINT",
    "rows": "BIGINT",
}
MONTHS = {
    "wiki": "VARCHAR",
    "month": "VARCHAR",
    "total_views": "BIGINT",
    "pages": "BIGINT",
    "kept": "BIGINT",
    "bytes_read": "BIGINT",
}

log = logging.getLogger(__name__)


class DumpOrderError(Exception):
    """The file is not sorted by wiki, so stopping early would miss rows."""


class IncompleteMonth(Exception):
    """A month's file that cannot be trusted: cut short, damaged, or off Wikimedia's total."""


@dataclass
class MonthViews:
    wiki: str
    month: str
    total_views: int
    rows: int
    pages: int


def bz2_lines(chunks: Iterable[bytes]) -> Iterator[bytes]:
    decompressor = bz2.BZ2Decompressor()
    tail = b""
    for chunk in chunks:
        rest = chunk
        while rest:
            if decompressor.eof:
                decompressor = bz2.BZ2Decompressor()
            try:
                data = decompressor.decompress(rest)
            except OSError as error:
                raise IncompleteMonth("the bzip2 data is damaged") from error
            rest = decompressor.unused_data if decompressor.eof else b""
            if data:
                lines = (tail + data).split(b"\n")
                tail = lines.pop()
                yield from lines
    if not decompressor.eof:
        raise IncompleteMonth("the bzip2 stream stopped before its end")
    if tail:
        yield tail


def _run(wiki: str, key: tuple[bytes, bytes] | None, views: int, mobile: int, rows: int) -> dict:
    page, title = key or (None, b"-")
    return {
        "wiki": wiki,
        "page_id": None if page is None else int(page),
        "title": None if title == b"-" else title.decode(errors="replace"),
        "views": views,
        "mobile": mobile,
        "rows": rows,
    }


def read_month(lines: Iterable[bytes], wikis: Sequence[str], stop_early: bool = True) -> Iterator[dict]:
    """The wanted wikis' rows, added up while the page and the title stay the same.

    A title's device rows mostly sit together, so far fewer rows come out than went in. Another page
    under the same title can sit between them, and then the title comes out twice for its page. Rows
    with no page come out with none: they count toward the wiki's total only.

    A line break in a title cuts its row in two, and the second half starts with no wiki. It is known by
    the half before it, which lacks fields, and is left out: read as a wiki, it would end the read.
    """
    wanted = {wiki.encode(): wiki for wiki in wikis}
    last = max(wanted, default=b"")
    current = b""
    prefix = None
    name = None
    run = None
    previous = None
    for line in lines:
        before, previous = previous, line
        # Most rows belong to a wiki nobody asked for: one prefix test settles those.
        if prefix is None or not line.startswith(prefix):
            wiki = line.partition(b" ")[0]
            if not wiki:
                continue
            # A whole row has five fields or six.
            if wiki not in wanted and before is not None and before.count(b" ") < 4:
                continue
            if stop_early:
                if wiki < current:
                    raise DumpOrderError(
                        f"the file is not sorted by wiki: {wiki.decode(errors='replace')} came after "
                        f"{current.decode(errors='replace')}"
                    )
                if wiki > last:
                    break
            if run is not None:
                yield _run(name, *run)
                run = None
            current, prefix, name = wiki, wiki + b" ", wanted.get(wiki)
        if name is None:
            continue
        match line.split(b" "):
            case [_, title, page, access, views, _] if views.isdigit():
                if page == b"null":
                    key = None
                elif page.isdigit():
                    key = (page, title)
                else:
                    continue
            case [_, _, access, views, _] if views.isdigit():
                key = None
            case _:
                continue
        seen = int(views)
        mobile = seen if access.startswith(b"mobile") else 0
        if run is not None and run[0] == key:
            run[1] += seen
            run[2] += mobile
            run[3] += 1
        else:
            if run is not None:
                yield _run(name, *run)
            run = [key, seen, mobile, 1]
    if run is not None:
        yield _run(name, *run)


def _reading(state: State) -> str:
    """SQL that reads every piece of the month being read."""
    pieces = sorted((state.root / READING).glob("*.parquet"))
    return f"read_parquet([{', '.join(quote(str(piece)) for piece in pieces)}])"


def stage_month(
    state: State, lines: Iterable[bytes], wikis: Sequence[str], month: str, stop_early: bool = True
) -> list[MonthViews]:
    """Puts the wanted wikis' rows in `reading`, a piece at a time, and adds each wiki up.

    The rows go to disk as they are read. A big wiki has tens of millions of pages in a month, more than
    fit in memory as Python objects.
    """
    # A read that died left its pieces here, and they are not this month's.
    shutil.rmtree(state.root / READING, ignore_errors=True)
    rows = read_month(lines, wikis, stop_early)
    piece = 0
    while state.write(f"{READING}/{piece:04d}", itertools.islice(rows, PIECE), STAGED) == PIECE:
        piece += 1
    found = {
        wiki: counts
        for wiki, *counts in state.con.execute(
            "select wiki, cast(sum(views) as bigint), cast(sum(rows) as bigint), count(distinct page_id) "
            f"from {_reading(state)} group by wiki"
        ).fetchall()
    }
    return [MonthViews(wiki, month, *found.get(wiki, (0, 0, 0))) for wiki in wikis]


def top_pages(state: State, wiki: str, keep: int) -> str:
    """SQL for the most-viewed pages of a wiki in `reading`, each under its most-viewed title."""
    reading = _reading(state)
    return f"""
        with page as (
            select page_id, cast(sum(views) as bigint) as views, cast(sum(mobile) as bigint) as mobile
            from {reading} where wiki = {quote(wiki)} and page_id is not null group by page_id
        ),
        top as materialized (select * from page order by views desc, page_id limit {int(keep)}),
        titled as (
            select r.page_id, r.title, sum(r.views) as seen
            from {reading} as r semi join top as t using (page_id)
            where r.wiki = {quote(wiki)} and r.title is not null
            group by r.page_id, r.title
        ),
        named as (select page_id, first(title order by seen desc, title) as title from titled group by page_id)
        select t.page_id, t.views, coalesce(n.title, '') as title, t.mobile
        from top as t left join named as n using (page_id)
        order by t.views desc, t.page_id
    """


def months_before(now: date, n: int) -> list[str]:
    index = now.year * 12 + now.month - 1
    return [_name(i) for i in range(index - n, index)]


def _name(index: int) -> str:
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _after(month: str) -> str:
    year, number = month.split("-")
    return _name(int(year) * 12 + int(number))


def _stored(state: State) -> list[dict]:
    if not state.exists("pageview_months"):
        return []
    rows = state.con.sql(f"select {', '.join(MONTHS)} from {state.table('pageview_months')}").fetchall()
    return [dict(zip(MONTHS, row, strict=True)) for row in rows]


def missing_wikis(state: State, wikis: Sequence[str], month: str) -> list[str]:
    have = {row["wiki"] for row in _stored(state) if row["month"] == month}
    return [wiki for wiki in dict.fromkeys(wikis) if wiki not in have]


def _read(
    http: Http, state: State, url: str, wikis: Sequence[str], month: str, stop_early: bool
) -> tuple[list[MonthViews], int]:
    chunks = http.stream(url)
    size = 0

    def counted() -> Iterator[bytes]:
        nonlocal size
        for chunk in chunks:
            size += len(chunk)
            yield chunk

    try:
        return stage_month(state, bz2_lines(counted()), wikis, month, stop_early), size
    finally:
        # Reading stops at the last wanted wiki, long before the file does.
        chunks.close()


def _download(
    http: Http, state: State, url: str, wikis: Sequence[str], month: str, stop_early: bool
) -> tuple[list[MonthViews], int] | None:
    attempt = 0
    while True:
        attempt += 1
        try:
            return _read(http, state, url, wikis, month, stop_early)
        except HttpError as error:
            if error.status == HTTPStatus.NOT_FOUND:
                return None
            raise
        except IncompleteMonth as error:
            if attempt == DOWNLOADS:
                raise IncompleteMonth(f"{month}: {error}") from error
        except httpx.TransportError:
            if attempt == DOWNLOADS:
                raise


def _expected(http: Http, wiki: str, month: str) -> int:
    year, number = month.split("-")
    next_year, next_number = _after(month).split("-")
    url = TOTAL_URL.format(wiki=wiki, y=year, m=number, ny=next_year, nm=next_number)
    items = http.get_json(url).get("items") or [{}]
    views = items[0].get("views")
    if views is None:
        raise IncompleteMonth(f"{wiki} {month}: Wikimedia gave no total to check against")
    return views


def load_month(
    http: Http,
    state: State,
    wikis: Sequence[str],
    month: str,
    keep: int,
    tolerance: float,
    stop_early: bool = True,
    dumps: str = DUMPS,
) -> bool:
    """Stores a month for the wikis that lack it. False when the file is not published yet."""
    missing = missing_wikis(state, wikis, month)
    if not missing:
        return True
    year, number = month.split("-")
    try:
        url = dumps.rstrip("/") + DUMP_PATH.format(y=year, m=number)
        read = _download(http, state, url, missing, month, stop_early)
        if read is None:
            return False
        months, size = read
        notes = []
        for views in months:
            # Seen in the files before December 2015: the views add up and no page can be told from another.
            if views.total_views and not views.pages:
                raise IncompleteMonth(
                    f"{views.wiki} {month}: no row names its page, as in the files before 2015-12"
                )
            expected = _expected(http, views.wiki, month)
            if abs(views.total_views - expected) > tolerance * expected:
                raise IncompleteMonth(
                    f"{views.wiki} {month}: the file adds up to {views.total_views:,} views, "
                    f"Wikimedia says {expected:,}"
                )
            exact = views.total_views == expected
            notes.append("matches Wikimedia's total" if exact else f"Wikimedia says {expected:,}")
        rows = _stored(state)
        lines = []
        for views, note in zip(months, notes, strict=True):
            kept = state.write(f"pageviews/{views.wiki}/{month}", top_pages(state, views.wiki, keep))
            rows.append(
                {
                    "wiki": views.wiki,
                    "month": month,
                    "total_views": views.total_views,
                    "pages": views.pages,
                    "kept": kept,
                    "bytes_read": size,
                }
            )
            lines.append(
                f"{views.wiki} {month}: {size / 1e6:.1f} MB read, {views.rows:,} rows, {views.pages:,} pages, "
                f"{kept:,} kept, {views.total_views:,} views, {note}"
            )
        state.write("pageview_months", rows, MONTHS)
    finally:
        shutil.rmtree(state.root / READING, ignore_errors=True)
    for line in lines:
        log.info(line)
    return True
