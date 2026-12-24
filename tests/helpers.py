from collections.abc import Callable, Sequence

import httpx

from trivium.http import Http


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
