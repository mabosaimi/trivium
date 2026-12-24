from collections.abc import Callable, Sequence

import httpx

from trivium.http import Http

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
