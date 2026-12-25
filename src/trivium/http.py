import logging
import time
from collections.abc import Callable, Iterator

import httpx

from trivium import __version__

TRIES = 5
LONGEST_WAIT = 300.0
LAG_BUDGET = 1800.0
# A source that makes the run wait is named in the log each time the waits add up to this many seconds.
SAID_EVERY = 60.0
CHUNK = 1024 * 1024
# Requests a minute. Wikimedia allows 10 with no contact in the User-Agent and 200 with one.
ANONYMOUS = 8
KNOWN = 150
# The token is Wikimedia's. No other host is sent it.
TOKEN_HOSTS = ("wikipedia.org", "wikidata.org", "wikimedia.org")

log = logging.getLogger(__name__)


class HttpError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class MwError(HttpError):
    """A MediaWiki API error that is not "slow down"."""

    def __init__(self, code: str, data: dict):
        super().__init__(f"{code}: {data.get('info', '')}")
        self.code = code
        self.data = data


def _retry_after(response: httpx.Response, default: float) -> float:
    try:
        seconds = float(response.headers["Retry-After"])
    except (KeyError, ValueError):
        seconds = default
    return min(max(seconds, 0.0), LONGEST_WAIT)


class Http:
    def __init__(
        self,
        contact: str | None = None,
        token: str | None = None,
        per_minute: int | None = None,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ):
        if contact is not None and (not contact.startswith("https://") or "@" in contact):
            raise ValueError("the contact is an https:// address, never an email")
        identity = f" ({contact})" if contact else ""
        self.user_agent = f"trivium-bot/{__version__}{identity} httpx/{httpx.__version__}"
        self.per_minute = per_minute or (KNOWN if contact or token else ANONYMOUS)
        self._token = token
        self._client = httpx.Client(
            headers={"User-Agent": self.user_agent}, transport=transport, follow_redirects=True, timeout=60
        )
        self._sleep = sleep
        self._clock = clock
        self._last: float | None = None
        self._unsaid = 0.0

    def get_json(self, url: str, params: dict[str, str] | None = None) -> dict:
        return self._send(url, params).json()

    def mw(self, api_url: str, params: dict[str, str]) -> dict:
        waited = 0.0
        while True:
            response = self._send(api_url, {**params, "format": "json", "maxlag": "5"})
            data = response.json()
            error = data.get("error")
            if not error:
                return data
            code = error.get("code", "")
            if code not in ("maxlag", "ratelimited"):
                raise MwError(code, error)
            wait = _retry_after(response, 5.0)
            if waited + wait > LAG_BUDGET:
                raise HttpError(f"{api_url} still answers {code} after {waited:.0f} seconds")
            self._wait(wait, response.url.host, code)
            waited += wait

    def stream(self, url: str) -> Iterator[bytes]:
        response = self._send(url, stream=True)
        try:
            yield from response.iter_bytes(CHUNK)
        finally:
            response.close()

    def _wait(self, seconds: float, host: str, why: str) -> None:
        """Sleeps because a source said to or did not answer. A slow run then shows whose doing it is."""
        self._sleep(seconds)
        self._unsaid += seconds
        if self._unsaid >= SAID_EVERY:
            log.info("waited %.0f s for %s: %s", self._unsaid, host, why)
            self._unsaid = 0.0

    def _pace(self) -> None:
        gap = 60 / self.per_minute
        now = self._clock()
        if self._last is not None and now - self._last < gap:
            self._sleep(self._last + gap - now)
            now = self._clock()
        self._last = now

    def _send(self, url: str, params: dict[str, str] | None = None, stream: bool = False) -> httpx.Response:
        attempt = 0
        while True:
            attempt += 1
            if not stream:
                self._pace()
            request = self._client.build_request("GET", url, params=params)
            host = request.url.host
            if self._token and any(host == known or host.endswith(f".{known}") for known in TOKEN_HOSTS):
                request.headers["Authorization"] = f"Bearer {self._token}"
            try:
                response = self._client.send(request, stream=stream)
            except httpx.TransportError as error:
                # A stream's reader starts the file again itself, so only a slow start is retried here.
                if stream and not isinstance(error, httpx.TimeoutException):
                    raise
                failure, wait, why = HttpError(f"no answer: {url}"), 2.0**attempt, "no answer"
            else:
                status = response.status_code
                if status < 400:
                    return response
                response.close()
                failure, why = HttpError(f"{status} from {url}", status), str(status)
                if status in (429, 503):
                    wait = _retry_after(response, 30.0)
                elif status >= 500:
                    wait = 2.0**attempt
                else:
                    raise failure
            if attempt == TRIES:
                raise failure
            self._wait(wait, host, why)
