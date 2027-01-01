import gzip
import json
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import yaml

from trivium.http import Http
from trivium.pools import POOL
from trivium.profile import Profile
from trivium.sources import pageviews, qrank, wiki, wikidata
from trivium.state import State
from trivium.things import build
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


def facts(
    qid="Q9000000002", labels=None, aliases=None, deprecated=None, descriptions=None, preferred=None, **claims
) -> ThingFacts:
    """A thing. `P31=["Q5"]` makes item claims of normal rank. SOME and NONE stand for an unknown value and none."""
    found: dict[str, list[tuple[str, str, str]]] = {}
    for rank, group in (("normal", claims), ("preferred", preferred or {}), ("deprecated", deprecated or {})):
        for prop, values in group.items():
            for value in values:
                found.setdefault(prop, []).append(
                    (*(value if isinstance(value, tuple) else ("item", value)), rank)
                )
    return ThingFacts(qid, labels or {}, aliases or {}, found, descriptions or {})


# Real rows, read from Wikidata on 2026-12-24 and cut down to the links the tests use.
REF_ROWS = [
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
    {"qid": "Q599558", "label": "erotic film", "p279": ["Q181001"]},
    {"qid": "Q747483", "label": "erotic literature", "p279": ["Q8242", "Q181001"]},
    {"qid": "Q131524", "label": "entrepreneur", "p279": ["Q43845"]},
    {"qid": "Q2006045", "label": "business oligarch", "p279": ["Q911554", "Q66384772"]},
    {"qid": "Q911554", "label": "business magnate", "p279": ["Q131524", "Q43845"]},
    {"qid": "Q66384772", "label": "oligarch", "p279": ["Q1097498"]},
    {
        "qid": "Q4002666",
        "label": "military physician",
        "p279": ["Q39631", "Q47064"],
        "names": {"en": ["military physician", "military doctor"]},
    },
    # What an occupation or a position is called: its label, aliases and the forms of the label, cut down.
    {"qid": "Q39631", "label": "physician", "names": {"en": ["physician", "doctor"]}},
    {"qid": "Q33999", "label": "actor", "names": {"en": ["actor", "actress"], "ar": ["ممثل", "ممثلة"]}},
    {
        "qid": "Q177220",
        "label": "singer",
        "p279": ["Q639669"],
        "names": {"en": ["singer", "vocalist"], "ar": ["مغنٍّ", "مطرب", "مغنية"]},
    },
    {"qid": "Q639669", "label": "musician", "names": {"en": ["musician"], "ar": ["موسيقي"]}},
    {"qid": "Q2252262", "label": "rapper", "p279": ["Q2643890"], "names": {"en": ["rapper", "rap artist"]}},
    {"qid": "Q2643890", "label": "vocalist", "p279": ["Q639669", "Q177220"]},
    {"qid": "Q82955", "label": "politician", "names": {"en": ["politician", "political figure"]}},
    {"qid": "Q43845", "label": "businessperson", "names": {"en": ["businessperson", "businessman"]}},
    {
        "qid": "Q11696",
        "label": "President of the United States",
        "p31": ["Q30461"],
        "names": {"en": ["President of the United States", "US President"]},
    },
    {"qid": "Q30461", "label": "president", "p279": ["Q82955"]},
    {"qid": "Q1400381", "label": "Military Governor", "p279": ["Q132050"]},
    {"qid": "Q36180", "label": "writer", "names": {"en": ["writer", "author"]}},
    {"qid": "Q6625963", "label": "novelist", "p279": ["Q36180"], "names": {"en": ["novelist"]}},
    {"qid": "Q28389", "label": "screenwriter", "names": {"en": ["screenwriter", "scenarist", "writer"]}},
    {"qid": "Q4964182", "label": "philosopher", "names": {"en": ["philosopher"]}},
    {"qid": "Q12362622", "label": "philanthropist", "p279": ["Q4887411"]},
    {"qid": "Q4887411", "label": "benefactor", "p279": ["Q8359428"]},
    {"qid": "Q8359428", "label": "social activist", "p279": ["Q15253558"]},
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
    {"qid": "Q27020041", "label": "sports season", "p279": ["Q13406554"]},
    {"qid": "Q15991303", "label": "association football league", "p279": ["Q623109", "Q1478437"]},
    {"qid": "Q10858737", "label": "MotoGP", "p31": ["Q17024704", "Q2312410"]},
    {"qid": "Q17024704", "label": "motorcycle racing series", "p279": ["Q13406554"]},
    {"qid": "Q2312410", "label": "sports discipline", "p279": ["Q31629"]},
    {"qid": "Q851", "label": "Saudi Arabia", "iso2": "SA"},
    {"qid": "Q45", "label": "Portugal", "iso2": "PT"},
    {"qid": "Q124943", "label": "Kingdom of Egypt", "p31": ["Q3024240"]},
]
REFS = Refs(REF_ROWS)
TODAY = date(2026, 12, 24)
CITY = {"P31": ["Q110571169"]}


def page(page_id: int, views: list[int], **over) -> dict:
    """A page as `seed` and `wikimedia` take it: an Arabic article whose item was never stored."""
    return {
        "wiki": "ar.wikipedia",
        "page_id": page_id,
        "title": f"صفحة {page_id}",
        "views": views,
        "ns": 0,
        "qid": f"Q{page_id}",
        "missing": False,
        "facts": None,
        "qrank": None,
        **over,
    }


def city(page_id: int, views: list[int], **over) -> dict:
    """A page nothing drops: its item is a city."""
    return page(page_id, views, facts=facts(f"Q{page_id}", **CITY), **over)


def reference(**over) -> dict:
    """The Arabic reference profile as data. `keep`, `candidates`, `wikis`, `languages` and `home` go where they live."""
    data = yaml.safe_load(Path("profiles/reference-ar.yaml").read_text(encoding="utf-8"))
    homes = {
        "keep": "things",
        "candidates": "things",
        "wikis": "audience",
        "languages": "audience",
        "home": "audience",
    }
    for name, value in over.items():
        (data[homes[name]] if name in homes else data)[name] = value
    return data


def _share(mobile: float | list[float], slot: int) -> float:
    return mobile[slot] if isinstance(mobile, list) else mobile


def seed(
    tmp_path: Path,
    pages: list[dict],
    months: Sequence[str] = ("2026-09", "2026-10", "2026-11"),
    total_views: int | None = None,
    qrank_total: int = 1_000_000,
) -> State:
    """A state as the earlier steps would leave it, holding these pages.

    A page is {wiki, page_id, title, views, ns, qid, missing, facts, qrank}, with an optional dump_title
    and an optional `mobile`, the share of its views that came from phones, as one number or one a month:
    nine in ten unless given. A month of under five views cannot show that share: it rounds to all of them.
    Each wiki's monthly total is `total_views`, or else the views of its pages added up.
    """
    state = State(tmp_path / "state")
    totals = []
    for name in sorted({page["wiki"] for page in pages}):
        for slot, month in enumerate(months):
            rows = [
                {
                    "page_id": page["page_id"],
                    "views": page["views"][slot],
                    "title": page.get("dump_title", page["title"].replace(" ", "_")),
                    "mobile": round(page["views"][slot] * _share(page.get("mobile", 0.9), slot)),
                }
                for page in pages
                if page["wiki"] == name and page["views"][slot]
            ]
            state.write(f"pageviews/{name}/{month}", rows, pageviews.VIEWS)
            total = total_views or sum(row["views"] for row in rows)
            totals.append(
                {"wiki": name, "month": month, "total_views": total, "pages": len(rows), "kept": len(rows)}
            )
    state.write("pageview_months", [{**row, "bytes_read": 0} for row in totals], pageviews.MONTHS)
    resolved = [
        {
            "wiki": page["wiki"],
            "page_id": page["page_id"],
            "ns": None if page["missing"] else page["ns"],
            "title": None if page["missing"] else page["title"],
            "qid": None if page["missing"] else page["qid"],
            "missing": page["missing"],
            "resolved_on": TODAY,
        }
        for page in pages
    ]
    state.write("pages", resolved, wiki.PAGES)
    things = {page["qid"]: page["facts"] for page in pages if page["facts"]}
    stamps = {"lastrevid": 1, "modified": "2026-12-20T10:00:00Z", "fetched_on": TODAY, "checked_on": TODAY}
    entities = [
        {
            "qid": qid,
            "labels": json.dumps(thing.labels, ensure_ascii=False),
            "aliases": json.dumps(thing.aliases, ensure_ascii=False),
            "descriptions": json.dumps(thing.descriptions, ensure_ascii=False),
            **stamps,
        }
        for qid, thing in things.items()
    ]
    state.write("entities", entities, wikidata.ENTITIES)
    claims = [
        {
            "qid": qid,
            "property": prop,
            "value_type": value_type,
            "value": value,
            "rank": rank,
            "qualifiers": "{}",
            "claim_hash": f"{prop}:{number}",
            "first_seen": TODAY,
            "last_seen": TODAY,
        }
        for qid, thing in things.items()
        for prop, group in thing.claims.items()
        for number, (value_type, value, rank) in enumerate(group)
    ]
    state.write("claims", claims, wikidata.CLAIMS)
    ranks = {page["qid"]: page["qrank"] for page in pages if page["qrank"] is not None}
    state.write("qrank", [{"qid": qid, "qrank": rank} for qid, rank in ranks.items()], qrank.QRANK)
    state.write("qrank_meta", [{"fetched_on": TODAY, "total": qrank_total}], qrank.META)
    refs = [
        {**row, "names": json.dumps(row.get("names", {}), ensure_ascii=False), "fetched_on": TODAY}
        for row in REF_ROWS
    ]
    state.write("refs", refs, wikidata.REFS)
    return state


def _statement(prop: str, datatype: str, value_type: str, value, rank: str = "normal") -> dict:
    snak = {"snaktype": value_type, "property": prop, "datatype": datatype}
    if value_type not in ("somevalue", "novalue"):
        snak = {**snak, "snaktype": "value", "datavalue": {"value": value}}
    return {"mainsnak": snak, "type": "statement", "rank": rank}


def _item_json(qid: str, thing: ThingFacts) -> dict:
    """A thing as Wikidata's API returns it. Its claims are item values, unknown or none."""
    return {
        "id": qid,
        "lastrevid": 1,
        "modified": "2026-12-20T10:00:00Z",
        "labels": {lang: {"language": lang, "value": text} for lang, text in thing.labels.items()},
        "aliases": {
            lang: [{"language": lang, "value": text} for text in group]
            for lang, group in thing.aliases.items()
        },
        "descriptions": {
            lang: {"language": lang, "value": text} for lang, text in thing.descriptions.items()
        },
        "claims": {
            prop: [
                _statement(prop, "wikibase-item", kind, {"id": value}, rank) for kind, value, rank in group
            ]
            for prop, group in thing.claims.items()
        },
    }


def _ref_json(row: dict) -> dict:
    claims = {
        prop: [_statement(prop, "wikibase-item", "item", {"id": qid}) for qid in row[key]]
        for prop, key in (("P31", "p31"), ("P279", "p279"), ("P17", "p17"))
        if row.get(key)
    }
    if row.get("iso2"):
        claims["P297"] = [_statement("P297", "external-id", "string", row["iso2"])]
    return {"id": row["qid"], "labels": {"en": {"language": "en", "value": row["label"]}}, "claims": claims}


def wikimedia(
    pages: list[dict], refs: Sequence[dict] = REF_ROWS
) -> Callable[[httpx.Request], httpx.Response]:
    """The wikis' APIs and Wikidata's, answering for these pages and these referenced items."""
    known = {(page["wiki"], page["page_id"]): page for page in pages}
    items = {row["qid"]: _ref_json(row) for row in refs}
    items |= {page["qid"]: _item_json(page["qid"], page["facts"]) for page in pages if page["facts"]}

    def reply(request: httpx.Request) -> httpx.Response:
        params = request.url.params
        if request.url.host == "www.wikidata.org":
            found = {qid: items.get(qid, {"id": qid, "missing": ""}) for qid in params["ids"].split("|")}
            return httpx.Response(200, json={"entities": found, "success": 1})
        answered = []
        for page_id in map(int, params["pageids"].split("|")):
            page = known.get((request.url.host.removesuffix(".org"), page_id))
            if page is None or page["missing"]:
                answered.append({"pageid": page_id, "missing": True})
                continue
            props = {"pageprops": {"wikibase_item": page["qid"]}} if page["qid"] else {}
            answered.append({"pageid": page_id, "ns": page["ns"], "title": page["title"], **props})
        return httpx.Response(200, json={"batchcomplete": True, "query": {"pages": answered}})

    return reply


MUSIC_IDS = {"wd:Q651785", "wd:Q3247658"}
# Real pages of ar.wikipedia and their items, as read on 2026-12-24: the most read first.
FOUND = [
    ("Q79", 400490, "مصر", "country", "geography", "EG", 39678, 5.848561, ["جمهوريّة مصر العربيّة"]),
    ("Q374365", 6915, "جدة", "city", "geography", "SA", 24924, 5.646635, []),
    ("Q651785", 83408, "هيفاء وهبي", "musician", "music", "LB", 21511, 5.582681, []),
    ("Q3247658", 1521, "فيروز", "musician", "music", "LB", 19361, 5.53695, ["نهاد حداد", "نهاد وديع حداد"]),
]
# The share of a page's views that came from phones, where it is not nine in ten.
PHONES = {83408: 0.97, 400490: 0.85}
LEFT_OUT = [
    ("Q149892", 819886, "كلب (جنس)", 362637, "excluded:adult-words", ""),
    ("Q101081443", 7898683, "منصة مدرستي", 126579, "unmapped-kind", "platform as a service"),
]


def good(
    root: Path, spoil: Callable[[list[dict], list[tuple[str, float]]], object] | None = None
) -> tuple[State, Profile]:
    """A state no check fails on, and its profile: four things, two to a category, all in the pool `names`.

    `spoil(things, pool)` may change the rows before they are written. A pool row is (item, weight).
    """
    pools = {"names": {"layer": "things", "purpose": "known", "size": 4, "min_per_category": 1}}
    profile = Profile.model_validate(reference(categories=["geography", "music"], pools=pools))
    things = [
        {
            "id": f"wd:{qid}",
            "kind": kind,
            "category": category,
            "regions": [region],
            "fame": (len(FOUND) - place) / len(FOUND),
            "fame_parts": {"views": float(views), "affinity": 3.0, "home": True, "raw": raw},
            "names": {"ar": {"name": name, "accept": accept}},
        }
        for place, (qid, _, name, kind, category, region, views, raw, accept) in enumerate(FOUND)
    ]
    pool = [(thing["id"], thing["fame"]) for thing in things]
    if spoil:
        spoil(things, pool)
    state = State(root / "state")
    languages = dict.fromkeys(
        [*profile.audience.languages, *(lang for thing in things for lang in thing["names"])]
    )
    state.write("things", things, build.thing_columns(list(languages)))
    state.write("pools/names", [{"item": item, "weight": weight} for item, weight in pool], POOL)
    months = [
        {
            "wiki": "ar.wikipedia",
            "month": month,
            "total_views": 84272217,
            "pages": 2207946,
            "kept": 200000,
            "bytes_read": 58720256,
        }
        for month in ("2026-09", "2026-10", "2026-11")
    ]
    state.write("pageview_months", months, pageviews.MONTHS)
    read = [(page_id, title, views) for _, page_id, title, _, _, _, views, _, _ in FOUND]
    read += [(page_id, title, views) for _, page_id, title, views, _, _ in LEFT_OUT]
    candidates = [
        {
            "wiki": "ar.wikipedia",
            "page_id": page_id,
            "title": title.replace(" ", "_"),
            "views": float(views),
            "monthly": [views] * 3,
            "mobile": PHONES.get(page_id, 0.9),
        }
        for page_id, title, views in read
    ]
    state.write("candidates", candidates, build.CANDIDATES)
    known = [(qid, page_id, title) for qid, page_id, title, *_ in [*FOUND, *LEFT_OUT]]
    pages = [
        {
            "wiki": "ar.wikipedia",
            "page_id": page_id,
            "ns": 0,
            "title": title,
            "qid": qid,
            "missing": False,
            "resolved_on": TODAY,
        }
        for qid, page_id, title in known
    ]
    state.write("pages", pages, wiki.PAGES)
    dropped = [
        {
            "wiki": "ar.wikipedia",
            "page_id": page_id,
            "title": title,
            "qid": qid,
            "views": float(views),
            "reason": reason,
            "detail": detail,
        }
        for qid, page_id, title, views, reason, detail in LEFT_OUT
    ]
    state.write("dropped", dropped, build.DROPPED)
    return state, profile


NOW = datetime(2026, 12, 24, tzinfo=UTC)


def read_jsonl(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as lines:
        return [json.loads(line) for line in lines]


def release(root: Path, spoil=None) -> Path | None:
    from trivium.outputs.release import write_release

    return write_release(*good(root / "state", spoil), root / "out", NOW)
