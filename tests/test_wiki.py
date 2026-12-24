import logging
from datetime import date

import httpx
import pytest
from helpers import client

from trivium.http import HttpError
from trivium.sources.wiki import api_url, lang_of, resolve_pages
from trivium.state import State

REPLY = {
    "batchcomplete": True,
    "query": {
        "pages": [
            {"pageid": 7087, "ns": 0, "title": "قناة الجزيرة", "pageprops": {"wikibase_item": "Q13477"}},
            {
                "pageid": 990000004,
                "ns": 14,
                "title": "تصنيف:مدن السعودية",
                "pageprops": {"wikibase_item": "Q9000000004"},
            },
            {"pageid": 990000001, "ns": 0, "title": "صفحة بلا عنصر"},
            {"pageid": 999999999, "missing": True},
        ]
    },
}
TODAY = date(2026, 12, 24)


def every_page(request):
    """Answers for any page asked: page N is article "T N" with item QN."""
    ids = [int(i) for i in request.url.params["pageids"].split("|")]
    pages = [{"pageid": i, "ns": 0, "title": f"T {i}", "pageprops": {"wikibase_item": f"Q{i}"}} for i in ids]
    return httpx.Response(200, json={"batchcomplete": True, "query": {"pages": pages}})


def asked(sent):
    return [len(r.url.params["pageids"].split("|")) for r in sent]


def rows(state, columns="page_id, ns, title, qid, missing"):
    return state.con.sql(f"select {columns} from {state.table('pages')} order by all").fetchall()


def test_reply_shapes(tmp_path):
    h, sent, _ = client([httpx.Response(200, json=REPLY)], per_minute=6000)
    s = State(tmp_path)
    assert resolve_pages(h, s, "ar.wikipedia", [7087, 990000004, 990000001, 999999999], TODAY) == 4
    assert rows(s) == [
        (7087, 0, "قناة الجزيرة", "Q13477", False),
        (990000001, 0, "صفحة بلا عنصر", None, False),
        (990000004, 14, "تصنيف:مدن السعودية", "Q9000000004", False),
        (999999999, None, None, None, True),
    ]
    assert rows(s, "distinct wiki, resolved_on") == [("ar.wikipedia", TODAY)]
    q = sent[0].url
    assert q.host == "ar.wikipedia.org" and q.params["pageids"] == "7087|990000004|990000001|999999999"
    assert (q.params["action"], q.params["prop"]) == ("query", "pageprops")
    assert (q.params["ppprop"], q.params["formatversion"]) == ("wikibase_item", "2")


def test_fifty_at_a_time(tmp_path):
    h, sent, _ = client(every_page, per_minute=6000)
    s = State(tmp_path)
    assert resolve_pages(h, s, "ar.wikipedia", list(range(1, 121)), TODAY) == 120
    assert asked(sent) == [50, 50, 20]
    assert rows(s, "count(*), count(distinct page_id)") == [(120, 120)]


def test_a_page_asked_twice_is_sent_once(tmp_path):
    h, sent, _ = client(every_page, per_minute=6000)
    assert resolve_pages(h, State(tmp_path), "ar.wikipedia", [5, 5, 5], TODAY) == 1
    assert sent[0].url.params["pageids"] == "5"


def test_known_pages_are_not_asked_again(tmp_path):
    h, sent, _ = client(every_page, per_minute=6000)
    s = State(tmp_path)
    resolve_pages(h, s, "ar.wikipedia", [7], date(2026, 12, 1))
    assert resolve_pages(h, s, "ar.wikipedia", [7], date(2026, 12, 11)) == 0
    assert resolve_pages(h, s, "ar.wikipedia", [7], date(2026, 12, 31)) == 0  # 30 days old is still fresh
    assert len(sent) == 1
    assert resolve_pages(h, s, "ar.wikipedia", [7], date(2027, 1, 1)) == 1
    assert len(sent) == 2
    assert rows(s, "page_id, resolved_on") == [(7, date(2027, 1, 1))]


def test_two_wikis_share_the_table(tmp_path):
    h, sent, _ = client(every_page, per_minute=6000)
    s = State(tmp_path)
    resolve_pages(h, s, "ar.wikipedia", [7087], TODAY)
    assert resolve_pages(h, s, "en.wikipedia", [7087], TODAY) == 1
    assert rows(s, "wiki, page_id") == [("ar.wikipedia", 7087), ("en.wikipedia", 7087)]
    assert [r.url.host for r in sent] == ["ar.wikipedia.org", "en.wikipedia.org"]


def test_a_continued_reply_is_followed(tmp_path):
    first = {
        "continue": {"ppcontinue": "x", "continue": "||"},
        "query": {
            "pages": [
                {"pageid": 1, "ns": 0, "title": "A", "pageprops": {"wikibase_item": "Q1"}},
                {"pageid": 2, "ns": 0, "title": "B"},
            ]
        },
    }
    second = {
        "batchcomplete": True,
        "query": {
            "pages": [
                {"pageid": 1, "ns": 0, "title": "A"},
                {"pageid": 2, "ns": 0, "title": "B", "pageprops": {"wikibase_item": "Q2"}},
            ]
        },
    }
    h, sent, _ = client([httpx.Response(200, json=first), httpx.Response(200, json=second)], per_minute=6000)
    s = State(tmp_path)
    assert resolve_pages(h, s, "ar.wikipedia", [1, 2], TODAY) == 2
    assert rows(s, "page_id, qid") == [(1, "Q1"), (2, "Q2")]
    assert sent[1].url.params["ppcontinue"] == "x" and sent[1].url.params["pageids"] == "1|2"


def test_a_reply_that_never_stops_continuing_fails(tmp_path):
    def reply(request):
        return httpx.Response(200, json={"continue": {"ppcontinue": "x"}, "query": {"pages": []}})

    h, sent, _ = client(reply, per_minute=6000)
    with pytest.raises(HttpError):
        resolve_pages(h, State(tmp_path), "ar.wikipedia", [1], TODAY)
    assert len(sent) < 100


def test_a_page_the_reply_leaves_out_is_stored_as_missing(tmp_path):
    reply = {"batchcomplete": True, "query": {"pages": [{"pageid": 1, "ns": 0, "title": "A"}]}}
    h, _, _ = client([httpx.Response(200, json=reply)], per_minute=6000)
    s = State(tmp_path)
    resolve_pages(h, s, "ar.wikipedia", [1, 2], TODAY)
    assert rows(s, "page_id, missing") == [(1, False), (2, True)]


def test_a_dead_run_keeps_what_it_saved(tmp_path):
    def dies_on_request_22(request, count=[0]):  # noqa: B006
        count[0] += 1
        return httpx.Response(400) if count[0] >= 22 else every_page(request)

    s = State(tmp_path)
    h, _, _ = client(dies_on_request_22, per_minute=6000)
    with pytest.raises(HttpError):
        resolve_pages(h, s, "ar.wikipedia", list(range(1, 1101)), TODAY)
    assert rows(s, "count(*), max(page_id)") == [(1000, 1000)]
    h, sent, _ = client(every_page, per_minute=6000)
    assert resolve_pages(h, s, "ar.wikipedia", list(range(1, 1101)), TODAY) == 100
    assert asked(sent) == [50, 50]
    assert rows(s, "count(*)") == [(1100,)]


def test_api_url_and_lang():
    assert api_url("ar.wikipedia") == "https://ar.wikipedia.org/w/api.php" and lang_of("ar.wikipedia") == "ar"


def test_progress_is_logged_at_each_save(tmp_path, caplog):
    h, _, _ = client(every_page, per_minute=6000)
    with caplog.at_level(logging.INFO, logger="trivium"):
        resolve_pages(h, State(tmp_path), "ar.wikipedia", list(range(1, 1051)), TODAY)
    assert caplog.messages == ["ar.wikipedia pages: 1,000 of 1,050", "ar.wikipedia pages: 1,050 of 1,050"]
