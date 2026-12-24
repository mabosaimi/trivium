import bz2
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass


class DumpOrderError(Exception):
    """The file is not sorted by wiki, so stopping early would miss rows."""


class IncompleteMonth(Exception):
    """The data ran out before the bzip2 stream ended."""


@dataclass
class MonthViews:
    wiki: str
    month: str
    total_views: int
    pages: dict[int, tuple[int, str]]


def bz2_lines(chunks: Iterable[bytes]) -> Iterator[bytes]:
    decompressor = bz2.BZ2Decompressor()
    tail = b""
    for chunk in chunks:
        rest = chunk
        while rest:
            if decompressor.eof:
                decompressor = bz2.BZ2Decompressor()
            data = decompressor.decompress(rest)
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
        self.total = 0
        # page ID -> [views, most-viewed title, that title's views]
        self.pages: dict[int, list] = {}
        self._run: list | None = None
        self._run_title = b""
        self._run_views = 0

    def add(self, page: int, title: bytes, views: int) -> None:
        self.total += views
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
                        f"{wiki.decode(errors='replace')} came after {current.decode(errors='replace')}"
                    )
                if wiki > last:
                    break
            current, prefix, tally = wiki, wiki + b" ", tallies.get(wiki)
        if tally is None:
            continue
        match line.split(b" "):
            case [_, title, page, _, views, _] if views.isdigit():
                if page == b"null":
                    tally.total += int(views)
                elif page.isdigit():
                    tally.add(int(page), title, int(views))
            case [_, _, _, views, _] if views.isdigit():
                tally.total += int(views)
    return [
        MonthViews(
            wiki,
            month,
            tally.total,
            {
                page: (views, title.decode(errors="replace"))
                for page, (views, title, _) in tally.pages.items()
            },
        )
        for wiki in wikis
        for tally in [tallies[wiki.encode()]]
    ]
