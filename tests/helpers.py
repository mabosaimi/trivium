from collections.abc import Callable, Sequence

import httpx

from trivium.http import Http
from trivium.things.facts import Refs, ThingFacts

# One month's file in miniature: ar.wikipedia among its neighbours, with page 7087 under three titles.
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


def client(
    replies: Sequence[httpx.Response | Exception] | Callable[[httpx.Request], httpx.Response], **kw
) -> tuple[Http, list[httpx.Request], list[float]]:
    """An Http on a fake transport. Returns it, the requests it sent and the sleeps it asked for.

    The clock is fake and moves only when the client sleeps.
    """
    sent: list[httpx.Request] = []
    slept: list[float] = []
    now = [0.0]
    queue = None if callable(replies) else iter(replies)

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        reply = replies(request) if queue is None else next(queue)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        now[0] += seconds

    http = Http(transport=httpx.MockTransport(handler), sleep=sleep, clock=lambda: now[0], **kw)
    return http, sent, slept


SOME, NONE = ("somevalue", ""), ("novalue", "")


def facts(qid="Q9000000002", labels=None, aliases=None, deprecated=None, **claims) -> ThingFacts:
    """A thing. `P31=["Q5"]` makes item claims of normal rank. SOME and NONE stand for an unknown value and none."""
    found: dict[str, list[tuple[str, str, str]]] = {}
    for rank, group in (("normal", claims), ("deprecated", deprecated or {})):
        for prop, values in group.items():
            for value in values:
                found.setdefault(prop, []).append(
                    (*(value if isinstance(value, tuple) else ("item", value)), rank)
                )
    return ThingFacts(qid, labels or {}, aliases or {}, found)


# Real rows, read from Wikidata on 2026-12-24 and cut down to the links the tests use.
REFS = Refs(
    [
        {"qid": "Q110571169", "label": "city in Saudi Arabia", "p279": ["Q515"]},
        {"qid": "Q515", "label": "city", "p279": ["Q7930989"]},
        {"qid": "Q486972", "label": "human settlement"},
        {"qid": "Q116291701", "label": "holy city of Islam", "p279": ["Q116291627"]},
        {"qid": "Q692581", "label": "holy city", "p279": ["Q7930989"]},
        {"qid": "Q63952888", "label": "anime television series", "p279": ["Q21191019"]},
        {"qid": "Q21191019", "label": "Japanese television series", "p279": ["Q5398426"]},
        {"qid": "Q476028", "label": "association football club", "p279": ["Q17270000", "Q847017"]},
        {"qid": "Q10800557", "label": "film actor", "p279": ["Q33999"]},
        {"qid": "Q488111", "label": "pornographic film actor", "p279": ["Q10800557", "Q852857", "Q33999"]},
        {"qid": "Q1027930", "label": "webcam model", "p279": ["Q3286043", "Q852857"]},
        {"qid": "Q3286043", "label": "erotic photography model", "p279": ["Q4610556", "Q852857"]},
        {"qid": "Q185529", "label": "pornographic film", "p31": ["Q201658"], "p279": ["Q291"]},
        {"qid": "Q131524", "label": "entrepreneur", "p279": ["Q43845"]},
        {
            "qid": "Q1153767",
            "label": "platform as a service",
            "p31": ["Q268592"],
            "p279": ["Q1382299", "Q483639", "Q241317"],
        },
        {"qid": "Q4167836", "label": "Wikimedia category", "p279": ["Q17442446"]},
        {"qid": "Q1476165", "label": "Prime Minister of Iraq", "p31": ["Q294414"], "p279": ["Q14212"]},
        {"qid": "Q14212", "label": "prime minister", "p279": ["Q2285706", "Q83307"]},
        {"qid": "Q2285706", "label": "head of government", "p279": ["Q82955", "Q294414"]},
        {"qid": "Q12251224", "label": "Crown Prince of Saudi Arabia", "p31": ["Q207293"]},
        {"qid": "Q207293", "label": "crown prince", "p279": ["Q2747456"]},
        {"qid": "Q2747456", "label": "prince", "p279": ["Q2478141"]},
        {
            "qid": "Q3346582",
            "label": "UNHCR Goodwill Ambassador",
            "p31": ["Q480319", "Q4164871"],
            "p279": ["Q5583669"],
        },
        {"qid": "Q5583669", "label": "goodwill ambassador", "p279": ["Q662729"]},
        {"qid": "Q31711", "label": "House of Saud", "p31": ["Q2006518"], "p17": ["Q851"]},
        {"qid": "Q255633", "label": "Saudi Pro League", "p31": ["Q15991303"], "p17": ["Q851"]},
        {"qid": "Q851", "label": "Saudi Arabia", "iso2": "SA"},
        {"qid": "Q45", "label": "Portugal", "iso2": "PT"},
        {"qid": "Q124943", "label": "Kingdom of Egypt", "p31": ["Q3024240"]},
    ]
)
