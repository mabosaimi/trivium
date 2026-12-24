import bz2
import heapq
import logging
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date
from http import HTTPStatus

import httpx

from trivium.http import Http, HttpError
from trivium.state import State

DUMP_URL = "https://dumps.wikimedia.org/other/pageview_complete/monthly/{y}/{y}-{m}/pageviews-{y}{m}-user.bz2"
TOTAL_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/aggregate/{wiki}/all-access/user/monthly/"
    "{y}{m}0100/{ny}{nm}0100"
)
DOWNLOADS = 3
VIEWS = {"page_id": "BIGINT", "views": "BIGINT", "title": "VARCHAR"}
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
    pages: dict[int, tuple[int, str]]
    rows: int = 0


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


class _Tally:
    def __init__(self) -> None:
        self.rows = 0
        self.total = 0
        # page ID -> [views, most-viewed title, that title's views]
        self.pages: dict[int, list] = {}
        self._run: list | None = None
        self._run_title = b""
        self._run_views = 0

    def count(self, views: int) -> None:
        self.rows += 1
        self.total += views

    def add(self, page: int, title: bytes, views: int) -> None:
        self.count(views)
        entry = self.pages.get(page)
        if entry is None:
            entry = self.pages[page] = [0, b"", 0]
        entry[0] += views
        if title == b"-":
            return
        # A title's device rows sit together in the file, so one run of rows is the title's views.
        if entry is not self._run or title != self._run_title:
            self._run, self._run_title, self._run_views = entry, title, 0
        self._run_views += views
        if self._run_views > entry[2]:
            entry[1], entry[2] = title, self._run_views


def read_month(
    lines: Iterable[bytes], wikis: Sequence[str], month: str, stop_early: bool = True
) -> list[MonthViews]:
    tallies = {wiki.encode(): _Tally() for wiki in wikis}
    last = max(tallies, default=b"")
    current = b""
    prefix = None
    tally = None
    for line in lines:
        # Most rows belong to a wiki nobody asked for: one prefix test settles those.
        if prefix is None or not line.startswith(prefix):
            wiki = line.partition(b" ")[0]
            if not wiki:
                continue
            if stop_early:
                if wiki < current:
                    raise DumpOrderError(
                        f"the file is not sorted by wiki: {wiki.decode(errors='replace')} came after "
                        f"{current.decode(errors='replace')}"
                    )
                if wiki > last:
                    break
            current, prefix, tally = wiki, wiki + b" ", tallies.get(wiki)
        if tally is None:
            continue
        match line.split(b" "):
            case [_, title, page, _, views, _] if views.isdigit():
                if page == b"null":
                    tally.count(int(views))
                elif page.isdigit():
                    tally.add(int(page), title, int(views))
            case [_, _, _, views, _] if views.isdigit():
                tally.count(int(views))
    return [
        MonthViews(
            wiki,
            month,
            tally.total,
            {
                page: (views, title.decode(errors="replace"))
                for page, (views, title, _) in tally.pages.items()
            },
            tally.rows,
        )
        for wiki in wikis
        for tally in [tallies[wiki.encode()]]
    ]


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
    http: Http, url: str, wikis: Sequence[str], month: str, stop_early: bool
) -> tuple[list[MonthViews], int]:
    chunks = http.stream(url)
    size = 0

    def counted() -> Iterator[bytes]:
        nonlocal size
        for chunk in chunks:
            size += len(chunk)
            yield chunk

    try:
        return read_month(bz2_lines(counted()), wikis, month, stop_early), size
    finally:
        # Reading stops at the last wanted wiki, long before the file does.
        chunks.close()


def _download(
    http: Http, url: str, wikis: Sequence[str], month: str, stop_early: bool
) -> tuple[list[MonthViews], int] | None:
    attempt = 0
    while True:
        attempt += 1
        try:
            return _read(http, url, wikis, month, stop_early)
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
) -> bool:
    """Stores a month for the wikis that lack it. False when the file is not published yet."""
    missing = missing_wikis(state, wikis, month)
    if not missing:
        return True
    year, number = month.split("-")
    read = _download(http, DUMP_URL.format(y=year, m=number), missing, month, stop_early)
    if read is None:
        return False
    months, size = read
    notes = []
    for views in months:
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
        top = heapq.nsmallest(keep, views.pages.items(), key=lambda item: (-item[1][0], item[0]))
        kept = state.write(
            f"pageviews/{views.wiki}/{month}",
            ({"page_id": page, "views": count, "title": title} for page, (count, title) in top),
            VIEWS,
        )
        rows.append(
            {
                "wiki": views.wiki,
                "month": month,
                "total_views": views.total_views,
                "pages": len(views.pages),
                "kept": kept,
                "bytes_read": size,
            }
        )
        lines.append(
            f"{views.wiki} {month}: {size / 1e6:.1f} MB read, {views.rows:,} rows, {len(views.pages):,} pages, "
            f"{kept:,} kept, {views.total_views:,} views, {note}"
        )
    state.write("pageview_months", rows, MONTHS)
    for line in lines:
        log.info(line)
    return True
