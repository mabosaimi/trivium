import logging
from collections.abc import Sequence
from datetime import date, timedelta

from trivium.http import Http, HttpError
from trivium.state import State

PAGES = {
    "wiki": "VARCHAR",
    "page_id": "BIGINT",
    "ns": "INTEGER",
    "title": "VARCHAR",
    "qid": "VARCHAR",
    "missing": "BOOLEAN",
    "resolved_on": "DATE",
}
KEY = ["wiki", "page_id"]
BATCH = 50
SAVE_EVERY = 20

log = logging.getLogger(__name__)


def api_url(wiki: str) -> str:
    return f"https://{wiki}.org/w/api.php"


def lang_of(wiki: str) -> str:
    return wiki.split(".")[0]


def _fresh(state: State, wiki: str, oldest: date) -> set[int]:
    if not state.exists("pages"):
        return set()
    rows = state.con.execute(
        f"select page_id from {state.table('pages')} where wiki = ? and resolved_on >= ?", [wiki, oldest]
    ).fetchall()
    return {page for (page,) in rows}


def _ask(http: Http, wiki: str, batch: Sequence[int]) -> dict[int, dict]:
    params = {
        "action": "query",
        "pageids": "|".join(str(page) for page in batch),
        "prop": "pageprops",
        "ppprop": "wikibase_item",
        "formatversion": "2",
    }
    found: dict[int, dict] = {}
    more: dict[str, str] = {}
    # A reply continues at most once per page asked.
    for _ in range(len(batch) + 1):
        data = http.mw(api_url(wiki), {**params, **more})
        for page in data.get("query", {}).get("pages", []):
            entry = found.setdefault(page["pageid"], {"pageprops": {}})
            entry["pageprops"].update(page.get("pageprops", {}))
            entry.update({name: value for name, value in page.items() if name != "pageprops"})
        more = data.get("continue") or {}
        if not more:
            return found
    raise HttpError(f"{wiki}: the reply never stopped continuing")


def resolve_pages(
    http: Http, state: State, wiki: str, page_ids: Sequence[int], today: date, max_age_days: int = 30
) -> int:
    """Stores title, namespace and Wikidata ID for the pages not resolved lately. Returns how many it asked about."""
    fresh = _fresh(state, wiki, today - timedelta(days=max_age_days))
    wanted = [page for page in dict.fromkeys(page_ids) if page not in fresh]
    rows: list[dict] = []
    for number, start in enumerate(range(0, len(wanted), BATCH), 1):
        batch = wanted[start : start + BATCH]
        found = _ask(http, wiki, batch)
        for page_id in batch:
            # A page the reply leaves out is stored as missing, or every run would ask for it again.
            page = found.get(page_id, {"missing": True})
            rows.append(
                {
                    "wiki": wiki,
                    "page_id": page_id,
                    "ns": page.get("ns"),
                    "title": page.get("title"),
                    "qid": page.get("pageprops", {}).get("wikibase_item"),
                    "missing": bool(page.get("missing")),
                    "resolved_on": today,
                }
            )
        done = start + len(batch)
        if number % SAVE_EVERY == 0 or done == len(wanted):
            state.merge("pages", rows, PAGES, KEY)
            rows = []
            log.info("%s pages: %s of %s", wiki, f"{done:,}", f"{len(wanted):,}")
    return len(wanted)
