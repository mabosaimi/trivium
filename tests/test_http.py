import logging

import httpx
import pytest
from helpers import client

from trivium.http import Http, HttpError, MwError

OK = {"ok": 1}
MIB = 1024 * 1024
LAGGED = {"error": {"code": "maxlag", "lag": 6}}


def test_user_agent_carries_the_repo_url():
    h = Http(contact="https://github.com/example/trivium")
    assert h.user_agent.startswith("trivium-bot/0.1.0 (https://github.com/example/trivium) httpx/")


def test_user_agent_without_a_contact_has_no_bracket():
    assert Http().user_agent.startswith("trivium-bot/0.1.0 httpx/")


def test_the_user_agent_is_sent():
    h, sent, _ = client([httpx.Response(200, json=OK)], contact="https://example.org/x")
    h.get_json("https://example.org/a")
    assert sent[0].headers["User-Agent"] == h.user_agent


@pytest.mark.parametrize(
    "contact", ["someone@example.com", "https://example.org/~me@home", "http://example.org/x", "example.org"]
)
def test_an_email_is_never_a_contact(contact):
    with pytest.raises(ValueError, match="contact"):
        Http(contact=contact)


def test_pace_follows_identity():
    paces = (Http().per_minute, Http(contact="https://example.org/x").per_minute, Http(token="t").per_minute)
    assert paces == (8, 150, 150)


def test_requests_are_spaced():
    h, sent, slept = client([httpx.Response(200, json={})] * 3)  # no contact: 8 a minute
    for _ in range(3):
        h.get_json("https://example.org/a")
    assert len(sent) == 3 and slept == [7.5, 7.5]


def test_429_waits_for_retry_after():
    replies = [httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, json=OK)]
    h, sent, slept = client(replies, per_minute=6000)
    assert h.get_json("https://example.org/a") == OK and 7.0 in slept and len(sent) == 2


def test_a_503_without_retry_after_waits_30_seconds():
    h, _, slept = client([httpx.Response(503), httpx.Response(200, json=OK)], per_minute=6000)
    assert h.get_json("https://example.org/a") == OK and slept == [30]


def test_a_wait_is_never_longer_than_300_seconds():
    replies = [httpx.Response(429, headers={"Retry-After": "86400"}), httpx.Response(200, json=OK)]
    h, _, slept = client(replies, per_minute=6000)
    assert h.get_json("https://example.org/a") == OK and slept == [300]


def test_maxlag_is_waited_out():
    replies = [
        httpx.Response(200, headers={"Retry-After": "5"}, json=LAGGED),
        httpx.Response(200, json={"entities": {}}),
    ]
    h, sent, slept = client(replies, per_minute=6000)
    assert (
        h.mw("https://www.wikidata.org/w/api.php", {"action": "wbgetentities"}) == {"entities": {}}
        and 5.0 in slept
    )
    assert sent[0].url.params["maxlag"] == "5" and sent[0].url.params["format"] == "json"


def test_a_rate_limit_error_is_waited_out_too():
    limited = httpx.Response(200, headers={"Retry-After": "9"}, json={"error": {"code": "ratelimited"}})
    h, _, slept = client([limited, httpx.Response(200, json=OK)], per_minute=6000)
    assert h.mw("https://www.wikidata.org/w/api.php", {"action": "query"}) == OK and slept == [9]


def test_lag_that_never_ends_gives_up_after_half_an_hour():
    h, sent, slept = client(
        lambda r: httpx.Response(200, headers={"Retry-After": "300"}, json=LAGGED), per_minute=6000
    )
    with pytest.raises(HttpError, match="maxlag"):
        h.mw("https://www.wikidata.org/w/api.php", {"action": "wbgetentities"})
    assert slept == [300] * 6 and len(sent) == 7


def test_a_wait_the_source_asked_for_is_said_once_it_has_cost_a_minute(caplog):
    replies = [httpx.Response(200, headers={"Retry-After": "25"}, json=LAGGED) for _ in range(3)]
    h, _, _ = client([*replies, httpx.Response(200, json=OK)], per_minute=6000)
    with caplog.at_level(logging.INFO, logger="trivium"):
        h.mw("https://www.wikidata.org/w/api.php", {"action": "query"})
    assert [record.getMessage() for record in caplog.records] == ["waited 75 s for www.wikidata.org: maxlag"]


def test_the_pace_is_not_said(caplog):
    h, _, slept = client([httpx.Response(200, json={})] * 10)
    with caplog.at_level(logging.INFO, logger="trivium"):
        for _ in range(10):
            h.get_json("https://example.org/a")
    assert sum(slept) > 60 and not caplog.records


def test_gives_up_after_five_tries():
    h, sent, slept = client(lambda r: httpx.Response(500), per_minute=6000)
    with pytest.raises(HttpError) as e:
        h.get_json("https://example.org/a")
    assert len(sent) == 5 and slept == [2, 4, 8, 16] and e.value.status == 500


@pytest.mark.parametrize("failure", [httpx.ReadTimeout("slow"), httpx.ReadError("dropped")])
def test_a_request_that_got_no_answer_is_tried_again(failure):
    h, sent, slept = client([failure, httpx.Response(200, json=OK)], per_minute=6000)
    assert h.get_json("https://example.org/a") == OK and len(sent) == 2 and slept == [2]


def test_a_404_is_not_retried_and_carries_its_status():
    h, sent, _ = client(lambda r: httpx.Response(404), per_minute=6000)
    with pytest.raises(HttpError) as e:
        list(h.stream("https://example.org/a.bz2"))
    assert e.value.status == 404 and len(sent) == 1


def test_an_api_error_carries_its_code():
    reply = httpx.Response(200, json={"error": {"code": "no-such-entity", "id": "Q999999999999"}})
    h, _, _ = client([reply], per_minute=6000)
    with pytest.raises(MwError) as e:
        h.mw("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "ids": "Q999999999999"})
    assert e.value.code == "no-such-entity" and e.value.data["id"] == "Q999999999999"


def test_the_token_goes_to_wikimedia_only():
    h, sent, _ = client(lambda r: httpx.Response(200, json=OK), token="abc")
    hosts = [
        "ar.wikipedia.org",
        "www.wikidata.org",
        "wikimedia.org",
        "qrank.toolforge.org",
        "notwikipedia.org",
    ]
    for host in hosts:
        h.get_json(f"https://{host}/a")
    assert [r.headers.get("Authorization") for r in sent] == ["Bearer abc"] * 3 + [None, None]


def test_redirects_are_followed():
    replies = [
        httpx.Response(302, headers={"Location": "https://example.org/b"}),
        httpx.Response(200, json=OK),
    ]
    h, sent, _ = client(replies)
    assert h.get_json("https://example.org/a") == OK and str(sent[1].url) == "https://example.org/b"


def test_stream_yields_the_body():
    body = bytes(range(256)) * (3 * 4096)
    h, _, _ = client([httpx.Response(200, content=body)])
    chunks = list(h.stream("https://example.org/a.bz2"))
    assert b"".join(chunks) == body and [len(c) for c in chunks] == [MIB, MIB, MIB]


def test_a_stream_is_not_paced():
    h, sent, slept = client(lambda r: httpx.Response(200, content=b"x"))
    for _ in range(2):
        list(h.stream("https://example.org/a.bz2"))
    assert len(sent) == 2 and slept == []


class Body(httpx.SyncByteStream):
    closed = False

    def __iter__(self):
        for _ in range(3):
            yield b"x" * MIB

    def close(self):
        self.closed = True


def test_a_stream_that_is_dropped_closes_its_connection():
    body = Body()
    h, _, _ = client([httpx.Response(200, stream=body)])
    chunks = h.stream("https://example.org/a.bz2")
    next(chunks)
    assert not body.closed
    chunks.close()
    assert body.closed
