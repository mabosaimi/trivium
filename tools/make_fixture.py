"""Rebuilds fixtures/ from fixtures/world.yaml.

The only program here that uses the network. Run it by hand: `uv run python tools/make_fixture.py`.
It asks as the anonymous client does, so it takes a few minutes.
"""

import bz2
import gzip
import json
import logging
import shutil
import statistics
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import httpx
import yaml

from trivium.http import Http
from trivium.profile import load_profile
from trivium.sources.wiki import api_url
from trivium.sources.wikidata import FORMS, WIKIDATA_API, sync_entities, sync_refs
from trivium.state import State
from trivium.things.screening import load_rules, rule_properties

ROOT = Path(__file__).resolve().parent.parent / "fixtures"
LANGUAGES = ["ar", "en", "mul"]
CLAIMS = [
    *("P31", "P279", "P106", "P136", "P39", "P53", "P97", "P17", "P27", "P495", "P118", "P297"),
    *("P569", "P570", "P18", "P1082"),
    *FORMS,
]
# Rows of other wikis around the ones read, as the real file has them.
NEIGHBOURS = [
    ("aa.wikipedia", "Main_Page", 1, 5),
    ("ar.wikibooks", "كتاب", 3, 9),
    ("ar.wikiquote", "اقتباس", 9, 4),
    ("zu.wikipedia", "Ikhasi_Elikhulu", 1, 7),
]
# The share of a page's views that came from phones, unless the world gives another.
MOBILE = 0.8
QRANK_TOTAL = 10**12
FILLER = "Q9999999999"

log = logging.getLogger("make_fixture")


def dump_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def statement(prop: str, qid: str) -> dict:
    value = {"entity-type": "item", "id": qid, "numeric-id": int(qid[1:])}
    snak = {"snaktype": "value", "property": prop, "datatype": "wikibase-item"}
    snak["datavalue"] = {"type": "wikibase-entityid", "value": value}
    return {"mainsnak": snak, "type": "statement", "rank": "normal"}


def invented_item(qid: str, item: dict) -> dict:
    return {
        "id": qid,
        "lastrevid": 1,
        "modified": "2026-12-24T00:00:00Z",
        "labels": {lang: {"language": lang, "value": text} for lang, text in item["labels"].items()},
        "aliases": {},
        "descriptions": {},
        "claims": {
            prop: [statement(prop, value) for value in values] for prop, values in item["claims"].items()
        },
    }


def trimmed(entity: dict) -> dict:
    """What the fixtures keep of an item: enough for every command, and small."""
    kept = {name: entity[name] for name in ("id", "lastrevid", "modified") if name in entity}
    for part in ("labels", "aliases", "descriptions"):
        kept[part] = {lang: found for lang, found in entity.get(part, {}).items() if lang in LANGUAGES}
    kept["claims"] = {
        prop: [
            {
                "mainsnak": {name: value for name, value in found["mainsnak"].items() if name != "hash"},
                "type": found["type"],
                "rank": found["rank"],
            }
            for found in entity["claims"][prop]
            if prop not in FORMS or _language(found) in LANGUAGES
        ]
        for prop in CLAIMS
        if prop in entity.get("claims", {})
    }
    return kept


def _language(found: dict) -> str | None:
    """The language of a form of a label: an item has one in every language, and the fixtures read three."""
    return found["mainsnak"].get("datavalue", {}).get("value", {}).get("language")


def merged(old: dict, new: dict) -> dict:
    """Both replies about one item. A reply in fewer languages must not lose the labels of a fuller one."""
    both = {**old, **new}
    for part in ("labels", "aliases", "descriptions", "claims"):
        if part in old or part in new:
            both[part] = {**old.get(part, {}), **new.get(part, {})}
    return both


class Recorder(httpx.BaseTransport):
    """Passes each request on to the live API and keeps every item that comes back."""

    def __init__(self) -> None:
        self.live = httpx.HTTPTransport()
        self.seen: dict[str, dict] = {}

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        response = self.live.handle_request(request)
        body = response.read()
        response.close()
        if response.status_code == httpx.codes.OK and request.url.host == "www.wikidata.org":
            for qid, entity in json.loads(body).get("entities", {}).items():
                if "missing" not in entity:
                    self.seen[qid] = merged(self.seen.get(qid, {}), entity)
        headers = {name: value for name, value in response.headers.items() if name.lower() == "retry-after"}
        return httpx.Response(response.status_code, headers=headers, content=body)


def by_device(wiki: str, title: str, page_id: int, views: int, mobile: float) -> str:
    """A title's rows as the real file has them: one for each way it was read."""
    phones = round(views * mobile)
    parts = (("desktop", views - phones), ("mobile-web", phones))
    return "".join(
        f"{wiki} {title} {page_id} {access} {count} A{count}\n" for access, count in parts if count
    )


def titles_and_pages(http: Http, qids: list[str], wikis: list[str]) -> dict[str, dict[str, dict]]:
    """For each wiki, each item's page: {qid: {page_id, ns, title}}."""
    sites = {wiki: wiki.split(".")[0] + "wiki" for wiki in wikis}
    params = {"action": "wbgetentities", "ids": "|".join(qids), "props": "sitelinks"}
    entities = http.mw(WIKIDATA_API, {**params, "sitefilter": "|".join(sites.values())})["entities"]
    pages: dict[str, dict[str, dict]] = {}
    for wiki, site in sites.items():
        linked = {
            qid: entity["sitelinks"][site]["title"]
            for qid, entity in entities.items()
            if site in entity["sitelinks"]
        }
        query = {"action": "query", "titles": "|".join(linked.values()), "formatversion": "2"}
        found = {page["title"]: page for page in http.mw(api_url(wiki), query)["query"]["pages"]}
        pages[wiki] = {
            qid: {"page_id": found[title]["pageid"], "ns": found[title]["ns"], "title": title}
            for qid, title in linked.items()
        }
    return pages


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    world = yaml.safe_load((ROOT / "world.yaml").read_text(encoding="utf-8"))
    months, items, invented = world["months"], world["items"], world["invented"]
    wikis = sorted({wiki for item in items for wiki in item["views"]})
    recorder = Recorder()
    http = Http(transport=recorder)
    pages = titles_and_pages(http, [item["qid"] for item in items], wikis)

    # One row for each title of each page: (wiki, title, page ID, views by month, share from phones).
    rows: list[tuple[str, str, int, list[int], float]] = []
    views_of: dict[str, list[int]] = {}
    for item in items:
        for wiki, views in item["views"].items():
            page = pages[wiki][item["qid"]]
            by_title = views if isinstance(views, dict) else {page["title"].replace(" ", "_"): views}
            share = item.get("mobile", MOBILE)
            rows += [(wiki, title, page["page_id"], monthly, share) for title, monthly in by_title.items()]
            if wiki == "ar.wikipedia":
                views_of[item["qid"]] = [sum(month) for month in zip(*by_title.values(), strict=True)]
    for page in invented["pages"]:
        title = page["title"].replace(" ", "_")
        rows.append((page["wiki"], title, page["page_id"], page["views"], page.get("mobile", MOBILE)))
        if page.get("qid") in invented["items"]:
            views_of[page["qid"]] = page["views"]

    for old in ("dumps", "totals", "wiki", "wikidata"):
        shutil.rmtree(ROOT / old, ignore_errors=True)
    totals: dict[str, list[int]] = {wiki: [] for wiki in wikis}
    for slot, month in enumerate(months):
        lines = [(*neighbour, 0.0) for neighbour in NEIGHBOURS]
        lines += [
            (wiki, title, page_id, monthly[slot], share)
            for wiki, title, page_id, monthly, share in rows
            if monthly[slot]
        ]
        # The real file is in byte order of the wiki, and a title's rows sit together.
        lines.sort(key=lambda line: (line[0].encode(), line[1].encode()))
        text = "".join(by_device(*line) for line in lines)
        name = f"pageviews-{month.replace('-', '')}-user.bz2"
        (ROOT / "dumps").mkdir(exist_ok=True)
        (ROOT / "dumps" / name).write_bytes(bz2.compress(text.encode()))
        for wiki in wikis:
            total = sum(views for line_wiki, _, _, views, _ in lines if line_wiki == wiki)
            totals[wiki].append(total)
            dump_json(
                ROOT / "totals" / wiki / f"{month.replace('-', '')}.json", {"items": [{"views": total}]}
            )

    affinity = {item["qid"]: item.get("affinity", 0) for item in items}
    audience = statistics.mean(totals["ar.wikipedia"])
    ranks = {
        qid: round(QRANK_TOTAL * statistics.median(monthly) / (audience * 2 ** affinity.get(qid, 0)))
        for qid, monthly in views_of.items()
    }
    ranks[FILLER] = QRANK_TOTAL - sum(ranks.values())
    if ranks[FILLER] <= 0:
        raise SystemExit("the items' shares add up to more than the whole ranking")
    listed = sorted(ranks.items(), key=lambda entry: (-entry[1], entry[0]))
    table = "Entity,QRank\n" + "".join(f"{qid},{rank}\n" for qid, rank in listed)
    with (
        (ROOT / "qrank.csv.gz").open("wb") as out,
        gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0) as packed,
    ):
        packed.write(table.encode())

    for wiki in wikis:
        known = {
            str(page["page_id"]): {"ns": page["ns"], "title": page["title"], "qid": qid}
            for qid, page in pages[wiki].items()
        }
        for page in invented["pages"]:
            if page["wiki"] == wiki and not page.get("missing"):
                known[str(page["page_id"])] = {"ns": page["ns"], "title": page["title"], "qid": page["qid"]}
        dump_json(ROOT / "wiki" / wiki / "pages.json", known)

    made_up = {qid: invented_item(qid, item) for qid, item in invented["items"].items()}
    answer = httpx.MockTransport(
        lambda request: httpx.Response(200, json={"entities": made_up, "success": 1})
    )
    today = datetime.now(UTC).date()
    extra = {
        prop
        for profile in sorted(ROOT.glob("profile-*.yaml"))
        for prop in rule_properties(load_rules(load_profile(profile)))
    }
    with tempfile.TemporaryDirectory() as scratch:
        state = State(Path(scratch))
        sync_entities(http, state, [item["qid"] for item in items], LANGUAGES[:2], today)
        sync_entities(Http(transport=answer, per_minute=6000), state, list(made_up), LANGUAGES[:2], today)
        sync_refs(http, state, today, extra, LANGUAGES[:2])
    for qid, entity in {**recorder.seen, **made_up}.items():
        dump_json(ROOT / "wikidata" / f"{qid}.json", trimmed(entity))
    size = sum(path.stat().st_size for path in ROOT.rglob("*") if path.is_file())
    log.info("%s items, %s bytes in fixtures/", len(recorder.seen) + len(made_up), f"{size:,}")


if __name__ == "__main__":
    main()
