import bz2
import tracemalloc

import pytest
from helpers import SAMPLE

from trivium.sources import pageviews
from trivium.sources.pageviews import (
    DumpOrderError,
    IncompleteMonth,
    bz2_lines,
    stage_month,
    top_pages,
)
from trivium.state import State


def read(tmp_path, rows, wikis=("ar.wikipedia",), **options):
    """What a file of these rows holds for each wiki: what it adds up to, and each page's views and title."""
    state = State(tmp_path)
    months = stage_month(state, rows, list(wikis), "2026-11", **options)
    pages = [
        {
            page: (views, title)
            for page, views, title, _ in state.con.execute(top_pages(state, wiki, 1000)).fetchall()
        }
        for wiki in wikis
    ]
    return list(zip(months, pages, strict=True))


def test_groups_by_page_id_and_folds_redirect_titles(tmp_path):
    [(m, pages)] = read(tmp_path, SAMPLE)
    assert (m.wiki, m.month) == ("ar.wikipedia", "2026-11")
    assert pages == {7087: (25008, "الجزيرة_(قناة)"), 1299: (40, "مصر")}
    assert m.total_views == 552696  # 25008 + 40 + the 527648 with no page ID
    assert (m.rows, m.pages) == (6, 2)


def test_a_page_seen_only_without_a_title_has_none(tmp_path):
    [(_, pages)] = read(tmp_path, [b"ar.wikipedia - 7087 mobile-web 15 A15"])
    assert pages == {7087: (15, "")}


def test_the_title_is_picked_by_its_views_on_every_device(tmp_path):
    rows = [
        b"ar.wikipedia A 5 desktop 60 A1",
        b"ar.wikipedia A 5 mobile-web 50 A1",
        b"ar.wikipedia B 5 desktop 100 A1",
    ]
    [(_, pages)] = read(tmp_path, rows)
    assert pages == {5: (210, "A")}


def test_a_page_s_views_from_phones_are_counted_apart(tmp_path):
    rows = [
        b"ar.wikipedia A 5 desktop 60 A1",
        b"ar.wikipedia A 5 mobile-app 5 A1",
        b"ar.wikipedia A 5 mobile-web 50 A1",
        b"ar.wikipedia B 5 mobile-web 100 A1",
        b"ar.wikipedia C 6 desktop 7 A1",
    ]
    state = State(tmp_path)
    stage_month(state, rows, ["ar.wikipedia"], "2026-11")
    assert state.con.execute(top_pages(state, "ar.wikipedia", 10)).fetchall() == [
        (5, 215, "A", 155),
        (6, 7, "C", 0),
    ]


def test_a_title_keeps_its_views_when_another_page_sits_between_its_rows(tmp_path):
    rows = [
        b"ar.wikipedia A 5 mobile-web 60 A1",
        b"ar.wikipedia A 6 mobile-web 1 A1",
        b"ar.wikipedia A 5 desktop 50 A1",
        b"ar.wikipedia B 5 desktop 100 A1",
    ]
    [(_, pages)] = read(tmp_path, rows)
    assert pages == {5: (210, "A"), 6: (1, "A")}


def test_one_title_on_two_pages_is_counted_apart(tmp_path):
    rows = [
        b"ar.wikipedia X 1 desktop 10 A1",
        b"ar.wikipedia X 2 desktop 30 A1",
        b"ar.wikipedia Y 2 desktop 35 A1",
    ]
    [(_, pages)] = read(tmp_path, rows)
    assert pages == {1: (10, "X"), 2: (65, "Y")}


def test_a_title_that_is_not_text_still_counts(tmp_path):
    [(m, pages)] = read(tmp_path, [b"ar.wikipedia \xff\xfe 5 desktop 3 A3"])
    assert pages == {5: (3, "\ufffd\ufffd")} and m.total_views == 3


def test_a_blank_line_is_skipped(tmp_path):
    [(_, pages)] = read(tmp_path, [SAMPLE[7], b"", SAMPLE[7]])
    assert pages == {1299: (80, "مصر")}


def test_stops_after_the_last_wanted_wiki(tmp_path):
    seen = []
    read(tmp_path, (seen.append(line) or line for line in SAMPLE))
    assert seen[-1].startswith(b"ar.wikiquote")  # en.wikipedia was never read


def test_a_full_scan_reads_to_the_end(tmp_path):
    seen = []
    read(tmp_path, (seen.append(line) or line for line in SAMPLE), stop_early=False)
    assert len(seen) == len(SAMPLE)


def test_a_full_scan_accepts_any_order(tmp_path):
    [(_, pages)] = read(tmp_path, [SAMPLE[7], SAMPLE[0], SAMPLE[3]], stop_early=False)
    assert pages == {1299: (40, "مصر"), 7087: (17549, "الجزيرة_(قناة)")}


def test_two_wikis_in_one_pass(tmp_path):
    (en, en_pages), (_, ar_pages) = read(tmp_path, SAMPLE, wikis=["en.wikipedia", "ar.wikipedia"])
    assert en_pages == {15580374: (99, "Main_Page")} and en.total_views == 99 and len(ar_pages) == 2


def test_two_wikis_with_the_same_page_id_keep_their_own(tmp_path):
    rows = [b"ar.wikipedia A 5 desktop 10 A1", b"en.wikipedia B 5 desktop 99 A1"]
    (_, ar), (_, en) = read(tmp_path, rows, wikis=["ar.wikipedia", "en.wikipedia"])
    assert ar == {5: (10, "A")} and en == {5: (99, "B")}


def test_out_of_order_wiki_is_an_error(tmp_path):
    with pytest.raises(DumpOrderError):
        read(tmp_path, [SAMPLE[3], SAMPLE[0], SAMPLE[4]])


def test_a_five_field_row_counts_toward_the_total_only(tmp_path):
    [(m, pages)] = read(tmp_path, [b"ar.wikipedia \xd8\xb9 desktop 12 A12"])
    assert pages == {} and (m.total_views, m.pages) == (12, 0)


def test_a_broken_row_is_skipped(tmp_path):
    rows = [
        b"ar.wikipedia",
        b"ar.wikipedia x 5 desktop many A1",
        b"ar.wikipedia x five desktop 3 A1",
        SAMPLE[7],
    ]
    [(m, pages)] = read(tmp_path, rows)
    assert pages == {1299: (40, "مصر")} and m.total_views == 40 and m.rows == 1


@pytest.mark.parametrize(
    "broken",
    [
        # The rest of the row sorts after every wiki, as in Wikimedia's file for June 2016.
        [b"ar.wikipedia ", "عرض null mobile-app 3 K3".encode()],
        # It sorts before the wiki it is in.
        [b"ar.wikipedia A", b"B null desktop 3 K3"],
        # Two line breaks in one title.
        [b"ar.wikipedia A", b"z", b"z null desktop 3 K3"],
    ],
)
def test_a_title_with_a_line_break_in_it_is_no_other_wiki(tmp_path, broken):
    [(m, pages)] = read(tmp_path, [*broken, SAMPLE[7]])
    assert pages == {1299: (40, "مصر")} and m.total_views == 40


def test_a_wanted_wiki_starts_right_after_a_broken_row(tmp_path):
    [(_, pages)] = read(tmp_path, [b"aa.wikipedia", SAMPLE[7]])
    assert pages == {1299: (40, "مصر")}


def test_a_wiki_that_never_appears_comes_back_empty(tmp_path):
    [(m, pages)] = read(tmp_path, SAMPLE, wikis=["zz.wikipedia"])
    assert pages == {} and (m.total_views, m.rows, m.pages) == (0, 0, 0)


def test_a_month_staged_in_pieces_adds_up_the_same(tmp_path, monkeypatch):
    rows = [
        b"ar.wikipedia A 1 desktop 10 A1",
        b"ar.wikipedia B 2 desktop 20 A1",
        b"ar.wikipedia C 3 desktop 30 A1",
        b"ar.wikipedia D 1 desktop 40 A1",
    ]
    # Four rows in pieces of two: the last piece is full, and the one after it is empty.
    monkeypatch.setattr(pageviews, "PIECE", 2)
    [(m, pages)] = read(tmp_path, rows)
    assert (m.total_views, m.rows, m.pages) == (100, 4, 3)
    assert pages == {1: (50, "D"), 2: (20, "B"), 3: (30, "C")}


def test_a_month_adds_up_nothing_left_from_a_read_that_died(tmp_path, monkeypatch):
    monkeypatch.setattr(pageviews, "PIECE", 1)
    # Three pieces from the read that died, and the next read writes over the first two only.
    died = [
        b"ar.wikipedia A 1 desktop 10 A1",
        b"ar.wikipedia B 2 desktop 20 A1",
        b"ar.wikipedia D 4 desktop 40 A1",
    ]
    stage_month(State(tmp_path), died, ["ar.wikipedia"], "2026-10")
    [(m, pages)] = read(tmp_path, [b"ar.wikipedia C 3 desktop 30 A1"])
    assert (m.total_views, m.rows, m.pages) == (30, 1, 1)
    assert pages == {3: (30, "C")}


def test_a_month_is_read_without_holding_its_pages(tmp_path):
    pages = 20_000
    rows = (b"ar.wikipedia Page_%d %d desktop 7 A7" % (n, n) for n in range(1, pages + 1))
    tracemalloc.start()
    try:
        [m] = stage_month(State(tmp_path), rows, ["ar.wikipedia"], "2026-11")
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert m.pages == pages
    # An entry for each page in Python comes to 7 MB here, and a big wiki has a thousand times these pages.
    assert peak < 1_000_000


def test_bz2_lines_handles_joined_streams_and_split_lines():
    data = bz2.compress(b"a 1\nb 2\n") + bz2.compress(b"c 3\n")
    assert list(bz2_lines(data[i : i + 7] for i in range(0, len(data), 7))) == [b"a 1", b"b 2", b"c 3"]


def test_a_last_line_without_a_line_break_is_kept():
    assert list(bz2_lines([bz2.compress(b"a 1\nb 2")])) == [b"a 1", b"b 2"]


def test_truncated_stream_raises():
    data = bz2.compress(b"\n".join(SAMPLE) * 200)
    with pytest.raises(IncompleteMonth):
        list(bz2_lines([data[: len(data) // 2]]))


def test_no_bytes_at_all_is_incomplete():
    with pytest.raises(IncompleteMonth):
        list(bz2_lines([]))


def test_damaged_data_is_incomplete():
    with pytest.raises(IncompleteMonth):
        list(bz2_lines([b"BZh91AY&SY this is not a bzip2 block"]))
