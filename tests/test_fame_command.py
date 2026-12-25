import bz2
import gzip
from datetime import date

import httpx
import pytest
import yaml
from helpers import SAMPLE, client
from typer.testing import CliRunner

from trivium import cli
from trivium.sources.pageviews import IncompleteMonth, load_month, months_before
from trivium.sources.qrank import load_qrank
from trivium.state import State

DUMP = bz2.compress(b"\n".join(SAMPLE) + b"\n")
QRANK = gzip.compress(b"Entity,QRank\nQ5296,4929654705\nQ178995,136706547\n")
NOW = "2026-12-24T00:00:00Z"


def serve(total=552696, dump=DUMP, missing=()):
    """Wikimedia in miniature: every month's file, each wiki's total and QRank.

    `total` is one figure for every wiki or a figure per wiki. `missing` months have no file yet.
    """

    def reply(request):
        url = str(request.url)
        if request.url.host == "dumps.wikimedia.org":
            if any(f"pageviews-{month.replace('-', '')}-user" in url for month in missing):
                return httpx.Response(404)
            return httpx.Response(200, content=dump)
        if request.url.host == "qrank.toolforge.org":
            return httpx.Response(200, content=QRANK)
        wiki = url.split("/aggregate/")[1].split("/")[0]
        views = total[wiki] if isinstance(total, dict) else total
        return httpx.Response(200, json={"items": [{"project": wiki, "views": views}]})

    return reply


def dropping(failures):
    """Drops the connection on the first `failures` requests for the file."""
    good = serve()
    left = [failures]

    def reply(request):
        if request.url.host == "dumps.wikimedia.org" and left[0]:
            left[0] -= 1
            return httpx.ReadError("connection dropped")
        return good(request)

    return reply


def files_asked(sent):
    return [r for r in sent if r.url.host == "dumps.wikimedia.org"]


def months_table(state):
    if not state.exists("pageview_months"):
        return []
    query = f"select wiki, month, total_views, pages, kept from {state.table('pageview_months')} order by all"
    return state.con.sql(query).fetchall()


def load(http, state, wikis=("ar.wikipedia",), month="2026-11", keep=200_000):
    return load_month(http, state, list(wikis), month, keep=keep, tolerance=0.005)


def test_months_before():
    assert months_before(date(2026, 12, 24), 3) == ["2026-09", "2026-10", "2026-11"]
    assert months_before(date(2026, 1, 1), 2) == ["2025-11", "2025-12"]


def test_a_month_is_stored_with_its_total(tmp_path):
    h, sent, _ = client(serve(), per_minute=6000)
    s = State(tmp_path)
    assert load(h, s) is True
    stored = s.con.sql(
        f"select page_id, views, title from {s.table('pageviews/ar.wikipedia/2026-11')} order by views desc"
    ).fetchall()
    assert stored == [(7087, 25008, "الجزيرة_(قناة)"), (1299, 40, "مصر")]
    assert months_table(s) == [("ar.wikipedia", "2026-11", 552696, 2, 2)]
    assert s.con.execute(f"select bytes_read from {s.table('pageview_months')}").fetchone() == (len(DUMP),)
    urls = [str(r.url) for r in sent]
    assert any(u.endswith("/monthly/2026/2026-11/pageviews-202611-user.bz2") for u in urls)
    assert any(u.endswith("/ar.wikipedia/all-access/user/monthly/2026110100/2026120100") for u in urls)


def test_total_mismatch_stores_nothing(tmp_path):
    h, _, _ = client(serve(total=600_000), per_minute=6000)
    s = State(tmp_path)
    with pytest.raises(IncompleteMonth, match="600,000"):
        load(h, s)
    assert list(tmp_path.iterdir()) == []


def test_a_month_whose_rows_name_no_page_is_refused(tmp_path):
    # Seen at Wikimedia on 2026-12-25: before December 2015 every row has "null" for its page.
    old = bz2.compress("ar.wikipedia مصر null desktop 40 A40\n".encode())
    h, _, _ = client(serve(total=40, dump=old), per_minute=6000)
    s = State(tmp_path)
    with pytest.raises(IncompleteMonth, match="names its page"):
        load(h, s, month="2015-11")
    assert list(tmp_path.iterdir()) == []


def test_a_total_inside_the_tolerance_is_accepted(tmp_path):
    h, _, _ = client(serve(total=555_000), per_minute=6000)  # 0.4% above what the file adds up to
    assert load(h, State(tmp_path)) is True


def test_a_reply_with_no_total_refuses_the_month(tmp_path):
    def reply(request):
        if request.url.host == "dumps.wikimedia.org":
            return httpx.Response(200, content=DUMP)
        return httpx.Response(200, json={"items": []})

    h, _, _ = client(reply, per_minute=6000)
    s = State(tmp_path)
    with pytest.raises(IncompleteMonth):
        load(h, s)
    assert not s.exists("pageview_months")


def test_two_wikis_come_from_one_read_of_the_file(tmp_path):
    h, sent, _ = client(serve(total={"ar.wikipedia": 552696, "en.wikipedia": 99}), per_minute=6000)
    s = State(tmp_path)
    assert load(h, s, wikis=["ar.wikipedia", "en.wikipedia"]) is True
    assert months_table(s) == [
        ("ar.wikipedia", "2026-11", 552696, 2, 2),
        ("en.wikipedia", "2026-11", 99, 1, 1),
    ]
    assert len(files_asked(sent)) == 1


def test_one_wrong_total_refuses_the_month_for_every_wiki(tmp_path):
    h, _, _ = client(serve(total={"ar.wikipedia": 552696, "en.wikipedia": 1000}), per_minute=6000)
    s = State(tmp_path)
    with pytest.raises(IncompleteMonth, match=r"en\.wikipedia"):
        load(h, s, wikis=["ar.wikipedia", "en.wikipedia"])
    assert not s.exists("pageviews/ar.wikipedia/2026-11") and not s.exists("pageview_months")


def test_keep_limits_the_pages_stored(tmp_path):
    h, _, _ = client(serve(), per_minute=6000)
    s = State(tmp_path)
    load(h, s, keep=1)
    assert s.con.sql(f"select page_id from {s.table('pageviews/ar.wikipedia/2026-11')}").fetchall() == [
        (7087,)
    ]
    assert months_table(s) == [("ar.wikipedia", "2026-11", 552696, 2, 1)]


def test_a_stored_month_is_not_fetched_again(tmp_path):
    h, sent, _ = client(serve(), per_minute=6000)
    s = State(tmp_path)
    load(h, s)
    before = len(sent)
    assert load(h, s) is True
    assert len(sent) == before


def test_only_the_wiki_that_is_missing_is_added(tmp_path):
    h, sent, _ = client(serve(total={"ar.wikipedia": 552696, "en.wikipedia": 99}), per_minute=6000)
    s = State(tmp_path)
    load(h, s)
    load(h, s, wikis=["ar.wikipedia", "en.wikipedia"])
    assert months_table(s) == [
        ("ar.wikipedia", "2026-11", 552696, 2, 2),
        ("en.wikipedia", "2026-11", 99, 1, 1),
    ]
    assert sum("/aggregate/ar.wikipedia/" in str(r.url) for r in sent) == 1


def test_a_month_not_published_yet_returns_false(tmp_path):
    h, _, _ = client(serve(missing=["2026-11"]), per_minute=6000)
    s = State(tmp_path)
    assert load(h, s) is False
    assert not s.exists("pageview_months")


def test_december_asks_for_january_as_the_end(tmp_path):
    h, sent, _ = client(serve(), per_minute=6000)
    load(h, State(tmp_path), month="2026-12")
    assert any(str(r.url).endswith("/monthly/2026120100/2027010100") for r in sent)


def test_a_broken_download_is_tried_again(tmp_path):
    h, sent, _ = client(dropping(1), per_minute=6000)
    assert load(h, State(tmp_path)) is True
    assert len(files_asked(sent)) == 2


def test_a_download_that_keeps_breaking_fails(tmp_path):
    h, sent, _ = client(dropping(3), per_minute=6000)
    s = State(tmp_path)
    with pytest.raises(httpx.ReadError):
        load(h, s)
    assert len(files_asked(sent)) == 3 and not s.exists("pageview_months")


def test_a_download_cut_short_is_tried_again(tmp_path):
    bodies = iter([DUMP[: len(DUMP) // 2], DUMP])
    good = serve()

    def reply(request):
        if request.url.host == "dumps.wikimedia.org":
            return httpx.Response(200, content=next(bodies))
        return good(request)

    h, sent, _ = client(reply, per_minute=6000)
    assert load(h, State(tmp_path)) is True
    assert len(files_asked(sent)) == 2


class Body(httpx.SyncByteStream):
    def __init__(self, parts):
        self.parts, self.pulled, self.closed = parts, 0, False

    def __iter__(self):
        for part in self.parts:
            self.pulled += 1
            yield part

    def close(self):
        self.closed = True


def test_the_download_stops_once_the_wikis_are_read(tmp_path, monkeypatch):
    first = bz2.compress(b"\n".join(SAMPLE[:9]) + b"\n")  # ends one wiki past ar.wikipedia
    body = Body([first, bz2.compress(SAMPLE[9] + b"\n")])
    monkeypatch.setattr("trivium.http.CHUNK", len(first))
    good = serve()

    def reply(request):
        if request.url.host == "dumps.wikimedia.org":
            return httpx.Response(200, stream=body)
        return good(request)

    h, _, _ = client(reply, per_minute=6000)
    s = State(tmp_path)
    assert load(h, s) is True
    assert body.pulled == 1 and body.closed
    assert s.con.execute(f"select bytes_read from {s.table('pageview_months')}").fetchone() == (len(first),)


def test_a_dropped_qrank_download_is_tried_again(tmp_path):
    h, sent, _ = client([httpx.ReadError("dropped"), httpx.Response(200, content=QRANK)])
    s = State(tmp_path / "state")
    load_qrank(h, s, date(2026, 12, 24))
    assert len(sent) == 2 and s.exists("qrank_meta")


def test_qrank_is_loaded_once_a_month(tmp_path):
    h, sent, _ = client(lambda r: httpx.Response(200, content=QRANK), per_minute=6000)
    s = State(tmp_path / "state")
    load_qrank(h, s, date(2026, 12, 24))
    load_qrank(h, s, date(2026, 12, 30))
    assert len(sent) == 1
    assert s.con.execute(f"select qrank from {s.table('qrank')} where qid = 'Q5296'").fetchone() == (
        4929654705,
    )
    meta = s.con.execute(f"select fetched_on, total from {s.table('qrank_meta')}").fetchone()
    assert meta == (date(2026, 12, 24), 5066361252)
    assert sorted(p.name for p in s.root.iterdir()) == ["qrank.parquet", "qrank_meta.parquet"]
    load_qrank(h, s, date(2027, 1, 24))
    assert len(sent) == 2


def test_a_qrank_download_that_fails_leaves_no_file(tmp_path):
    h, _, _ = client(lambda r: httpx.ReadError("connection dropped"), per_minute=6000)
    with pytest.raises(httpx.ReadError):
        load_qrank(h, State(tmp_path), date(2026, 12, 24))
    assert list(tmp_path.iterdir()) == []


def profile_file(tmp_path, months):
    profile = {
        "name": "t",
        "audience": {"languages": ["ar"], "wikis": ["ar.wikipedia"]},
        "categories": ["music"],
        "fame": {"months": months},
    }
    path = tmp_path / "profile.yaml"
    path.write_text(yaml.safe_dump(profile), encoding="utf-8")
    return path


def fame(tmp_path, monkeypatch, reply, months, *options, per_minute=6000):
    """Runs `trivium fame` against a fake Wikimedia. Returns the result and the state."""
    monkeypatch.setattr(
        cli, "make_http", lambda contact, fixtures=None: client(reply, per_minute=per_minute)[0]
    )
    state = tmp_path / "state"
    args = ["fame", "--profile", str(profile_file(tmp_path, months)), "--state", str(state), "--now", NOW]
    return CliRunner().invoke(cli.app, [*args, *options]), State(state)


def stored_months(state):
    return [month for _, month, *_ in months_table(state)]


def test_the_command_loads_the_window(tmp_path, monkeypatch):
    result, state = fame(tmp_path, monkeypatch, serve(), 2)
    assert result.exit_code == 0, result.output
    assert stored_months(state) == ["2026-10", "2026-11"]
    assert state.exists("qrank") and state.exists("qrank_meta")
    line = next(line for line in result.output.splitlines() if line.startswith("ar.wikipedia 2026-11:"))
    assert "6 rows, 2 pages, 2 kept, 552,696 views, matches Wikimedia's total" in line
    assert "requests a minute" not in result.output


def test_newest_months_come_first_under_a_cap(tmp_path, monkeypatch):
    result, state = fame(tmp_path, monkeypatch, serve(), 3, "--max-new-months", "1")
    assert result.exit_code == 0, result.output
    assert stored_months(state) == ["2026-11"]


def test_a_second_capped_run_takes_the_next_month(tmp_path, monkeypatch):
    fame(tmp_path, monkeypatch, serve(), 3, "--max-new-months", "1")
    result, state = fame(tmp_path, monkeypatch, serve(), 3, "--max-new-months", "1")
    assert result.exit_code == 0, result.output
    assert stored_months(state) == ["2026-10", "2026-11"]


def test_the_newest_month_may_not_be_out_yet(tmp_path, monkeypatch):
    result, state = fame(tmp_path, monkeypatch, serve(missing=["2026-11"]), 2)
    assert result.exit_code == 0, result.output
    assert stored_months(state) == ["2026-10"]
    assert "2026-11 is not out yet" in result.output


def test_an_older_month_with_no_file_fails(tmp_path, monkeypatch):
    result, _ = fame(tmp_path, monkeypatch, serve(missing=["2026-10"]), 2)
    assert result.exit_code == 1 and isinstance(result.exception, SystemExit)
    assert "2026-10" in result.output


def test_a_refused_month_ends_the_command_with_one_line(tmp_path, monkeypatch):
    result, state = fame(tmp_path, monkeypatch, serve(total=600_000), 2)
    assert result.exit_code == 1 and isinstance(result.exception, SystemExit)
    assert "Wikimedia says 600,000" in result.output
    assert stored_months(state) == []


def test_a_file_out_of_order_needs_a_full_scan(tmp_path, monkeypatch):
    dump = bz2.compress(b"\n".join([SAMPLE[3], SAMPLE[0], SAMPLE[7]]) + b"\n")
    result, state = fame(tmp_path, monkeypatch, serve(total=17589, dump=dump), 1)
    assert result.exit_code == 1 and stored_months(state) == []
    result, state = fame(tmp_path, monkeypatch, serve(total=17589, dump=dump), 1, "--full-scan")
    assert result.exit_code == 0, result.output
    assert stored_months(state) == ["2026-11"]


def test_the_files_can_come_from_a_mirror(tmp_path, monkeypatch):
    asked = []

    def behind(wikimedia):
        def reply(request):
            asked.append(str(request.url))
            if request.url.host == "mirror.example":
                return httpx.Response(200, content=DUMP)
            return wikimedia(request)

        return reply

    mirror = "https://mirror.example/wikimedia"
    # A mirror's file stands against Wikimedia's own total like any other.
    result, state = fame(tmp_path, monkeypatch, behind(serve(total=600_000)), 1, "--dumps", mirror)
    assert result.exit_code == 1 and stored_months(state) == []
    result, state = fame(tmp_path, monkeypatch, behind(serve()), 1, "--dumps", mirror)
    assert result.exit_code == 0, result.output
    assert f"{mirror}/other/pageview_complete/monthly/2026/2026-11/pageviews-202611-user.bz2" in asked
    assert not any("dumps.wikimedia.org" in url for url in asked)
    assert stored_months(state) == ["2026-11"]


def test_a_mirror_is_an_https_address(tmp_path, monkeypatch):
    result, state = fame(tmp_path, monkeypatch, serve(), 1, "--dumps", "ftp://mirror.example/wikimedia")
    assert result.exit_code == 2 and stored_months(state) == []


def test_with_no_contact_it_says_how_slowly_it_runs(tmp_path, monkeypatch):
    result, _ = fame(tmp_path, monkeypatch, serve(), 1, per_minute=None)
    assert "8 requests a minute" in result.output.splitlines()[0]


def test_only_a_contact_or_a_token_lifts_the_pace(monkeypatch):
    monkeypatch.delenv("WIKIMEDIA_TOKEN", raising=False)
    assert cli.make_http(None).per_minute == 8
    assert cli.make_http("https://example.org/bot").per_minute == 150
    monkeypatch.setenv("WIKIMEDIA_TOKEN", "secret")
    assert cli.make_http(None).per_minute == 150


def test_the_contact_can_come_from_the_environment(tmp_path, monkeypatch):
    seen = []

    def fake(contact, fixtures=None):
        seen.append(contact)
        return client(serve(), per_minute=6000)[0]

    monkeypatch.setattr(cli, "make_http", fake)
    monkeypatch.setenv("TRIVIUM_CONTACT", "https://example.org/bot")
    args = [
        "fame",
        "--profile",
        str(profile_file(tmp_path, 1)),
        "--state",
        str(tmp_path / "state"),
        "--now",
        NOW,
    ]
    assert CliRunner().invoke(cli.app, args).exit_code == 0
    assert seen == ["https://example.org/bot"]


def test_an_email_as_contact_is_refused(tmp_path, monkeypatch):
    monkeypatch.delenv("WIKIMEDIA_TOKEN", raising=False)
    args = [
        "fame",
        "--profile",
        str(profile_file(tmp_path, 1)),
        "--state",
        str(tmp_path / "state"),
        "--now",
        NOW,
    ]
    result = CliRunner().invoke(cli.app, [*args, "--contact", "someone@example.org"])
    assert result.exit_code == 2
    assert not (tmp_path / "state").exists()
