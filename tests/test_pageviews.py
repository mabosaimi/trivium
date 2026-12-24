import bz2

import pytest

from trivium.sources.pageviews import DumpOrderError, IncompleteMonth, bz2_lines, read_month

SAMPLE = [
    line.encode()
    for line in [
        "aa.wikipedia Main_Page 1 desktop 5 A5",
        "ar.wikibooks كتاب 3 desktop 9 A9",
        "ar.wikipedia - 7087 mobile-web 15 A15",
        "ar.wikipedia الجزيرة_(قناة) 7087 desktop 17549 A1",
        "ar.wikipedia الجزيرة_(قناة) 7087 mobile-web 100 A1",
        "ar.wikipedia خاص:بحث null desktop 527648 A1",
        "ar.wikipedia قناة_الجزيرة 7087 mobile-web 7344 A1",
        "ar.wikipedia مصر 1299 desktop 40 A1",
        "ar.wikiquote اقتباس 9 desktop 4 A4",
        "en.wikipedia Main_Page 15580374 desktop 99 A99",
    ]
]


def test_groups_by_page_id_and_folds_redirect_titles():
    [m] = read_month(SAMPLE, ["ar.wikipedia"], "2026-11")
    assert (m.wiki, m.month) == ("ar.wikipedia", "2026-11")
    assert m.pages == {7087: (25008, "الجزيرة_(قناة)"), 1299: (40, "مصر")}
    assert m.total_views == 552696  # 25008 + 40 + the 527648 with no page ID


def test_a_page_seen_only_without_a_title_has_none():
    [m] = read_month([b"ar.wikipedia - 7087 mobile-web 15 A15"], ["ar.wikipedia"], "2026-11")
    assert m.pages == {7087: (15, "")}


def test_the_title_is_picked_by_its_views_on_every_device():
    rows = [
        b"ar.wikipedia A 5 desktop 60 A1",
        b"ar.wikipedia A 5 mobile-web 50 A1",
        b"ar.wikipedia B 5 desktop 100 A1",
    ]
    [m] = read_month(rows, ["ar.wikipedia"], "2026-11")
    assert m.pages == {5: (210, "A")}


def test_one_title_on_two_pages_is_counted_apart():
    rows = [
        b"ar.wikipedia X 1 desktop 10 A1",
        b"ar.wikipedia X 2 desktop 30 A1",
        b"ar.wikipedia Y 2 desktop 35 A1",
    ]
    [m] = read_month(rows, ["ar.wikipedia"], "2026-11")
    assert m.pages == {1: (10, "X"), 2: (65, "Y")}


def test_a_blank_line_is_skipped():
    [m] = read_month([SAMPLE[7], b"", SAMPLE[7]], ["ar.wikipedia"], "2026-11")
    assert m.pages == {1299: (80, "مصر")}


def test_stops_after_the_last_wanted_wiki():
    seen = []
    read_month((seen.append(line) or line for line in SAMPLE), ["ar.wikipedia"], "2026-11")
    assert seen[-1].startswith(b"ar.wikiquote")  # en.wikipedia was never read


def test_a_full_scan_reads_to_the_end():
    seen = []
    read_month((seen.append(line) or line for line in SAMPLE), ["ar.wikipedia"], "2026-11", stop_early=False)
    assert len(seen) == len(SAMPLE)


def test_a_full_scan_accepts_any_order():
    [m] = read_month([SAMPLE[7], SAMPLE[0], SAMPLE[3]], ["ar.wikipedia"], "2026-11", stop_early=False)
    assert m.pages == {1299: (40, "مصر"), 7087: (17549, "الجزيرة_(قناة)")}


def test_two_wikis_in_one_pass():
    en, ar = read_month(SAMPLE, ["en.wikipedia", "ar.wikipedia"], "2026-11")
    assert en.pages == {15580374: (99, "Main_Page")} and en.total_views == 99 and len(ar.pages) == 2


def test_out_of_order_wiki_is_an_error():
    with pytest.raises(DumpOrderError):
        read_month([SAMPLE[3], SAMPLE[0], SAMPLE[4]], ["ar.wikipedia"], "2026-11")


def test_a_five_field_row_counts_toward_the_total_only():
    [m] = read_month([b"ar.wikipedia \xd8\xb9 desktop 12 A12"], ["ar.wikipedia"], "2026-11")
    assert m.pages == {} and m.total_views == 12


def test_a_broken_row_is_skipped():
    rows = [
        b"ar.wikipedia",
        b"ar.wikipedia x 5 desktop many A1",
        b"ar.wikipedia x five desktop 3 A1",
        SAMPLE[7],
    ]
    [m] = read_month(rows, ["ar.wikipedia"], "2026-11")
    assert m.pages == {1299: (40, "مصر")} and m.total_views == 40


def test_a_wiki_that_never_appears_comes_back_empty():
    [m] = read_month(SAMPLE, ["zz.wikipedia"], "2026-11")
    assert m.pages == {} and m.total_views == 0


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
