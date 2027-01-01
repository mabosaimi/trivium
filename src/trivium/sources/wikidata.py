import hashlib
import json
import logging
from collections.abc import Collection, Iterator, Sequence
from datetime import date, timedelta

from trivium.http import Http, HttpError, MwError
from trivium.state import State, quote

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
REF_PROPERTIES = ["P31", "P106", "P136", "P39", "P53", "P17", "P27", "P495", "P118", "P3450"]
ENTITIES = {
    "qid": "VARCHAR",
    "lastrevid": "BIGINT",
    "modified": "VARCHAR",
    "labels": "VARCHAR",
    "aliases": "VARCHAR",
    "descriptions": "VARCHAR",
    "languages": "VARCHAR[]",
    "fetched_on": "DATE",
    "checked_on": "DATE",
}
CLAIMS = {
    "qid": "VARCHAR",
    "property": "VARCHAR",
    "value_type": "VARCHAR",
    "value": "VARCHAR",
    "rank": "VARCHAR",
    "qualifiers": "VARCHAR",
    "claim_hash": "VARCHAR",
    "first_seen": "DATE",
    "last_seen": "DATE",
}
REFS = {
    "qid": "VARCHAR",
    "label": "VARCHAR",
    "p31": "VARCHAR[]",
    "p279": "VARCHAR[]",
    "p17": "VARCHAR[]",
    "iso2": "VARCHAR",
    # What the item is called in each language held: its label, its aliases, the female and male forms of the label.
    "names": "VARCHAR",
    "languages": "VARCHAR[]",
    "fetched_on": "DATE",
}
BATCH = 50
SAVE_REFS_EVERY = 1000
# The datatypes later steps read, and the value type each is stored as.
KEPT = {"wikibase-item": "item", "quantity": "quantity", "time": "time"}
DETAILS = ["lastrevid", "modified", "labels", "aliases", "descriptions", "languages"]
# Female form of label, male form of label.
FORMS = ("P2521", "P3321")
INCOMING = {name: kind for name, kind in CLAIMS.items() if kind != "DATE"}
TOUCHED = {"qid": "VARCHAR", **{name: ENTITIES[name] for name in DETAILS}, "fetched": "BOOLEAN"}

log = logging.getLogger(__name__)


def _text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _ask(http: Http, params: dict[str, str], ids: Sequence[str]) -> dict[str, dict]:
    """Returns the items that exist, each under the ID asked. Sends as many requests as that takes."""
    found: dict[str, dict] = {}
    left = list(ids)
    while left:
        try:
            data = http.mw(WIKIDATA_API, {**params, "ids": "|".join(left)})
        except MwError as error:
            # An ID that cannot be an item's fails the whole request, and the error names it.
            bad = error.data.get("id")
            if error.code != "no-such-entity" or bad not in left:
                raise
            left = [qid for qid in left if qid != bad]
            continue
        answered = data.get("entities", {})
        if not any(qid in answered for qid in left):
            raise HttpError("Wikidata answered none of the items asked")
        # An ID with no item behind it comes back marked missing.
        found.update({qid: entity for qid, entity in answered.items() if "missing" not in entity})
        # A reply over the size limit leaves whole items out and says so only in a warning.
        left = [qid for qid in left if qid not in answered]
    return found


def _batches(
    http: Http, qids: Sequence[str], props: str, languages: Sequence[str] = ()
) -> Iterator[tuple[list[str], dict[str, dict]]]:
    """Asks for the items 50 at a time. Yields each batch with the items found."""
    params = {"action": "wbgetentities", "props": props}
    if languages:
        params["languages"] = "|".join(languages)
    for start in range(0, len(qids), BATCH):
        batch = list(qids[start : start + BATCH])
        yield batch, _ask(http, params, batch)


def revisions(http: Http, qids: Sequence[str]) -> dict[str, int]:
    """The latest revision of each item that exists."""
    return {
        qid: entity["lastrevid"] for _, found in _batches(http, qids, "info") for qid, entity in found.items()
    }


def fetch_entities(http: Http, qids: Sequence[str], languages: Sequence[str]) -> Iterator[dict]:
    """Yields each item that exists, in full."""
    for _, found in _batches(http, qids, "info|labels|aliases|descriptions|claims", _with_shared(languages)):
        for qid, entity in found.items():
            # A merged item comes back with its new ID inside. It is kept under the ID asked.
            yield {**entity, "id": qid}


def _with_shared(languages: Collection[str]) -> list[str]:
    return list(dict.fromkeys([*languages, "mul"]))


def _value(snak: dict) -> tuple[str, str | dict] | None:
    """A snak's value type and value, or None when no later step reads its kind."""
    kind = "media" if snak["property"] == "P18" else KEPT.get(snak.get("datatype"))
    if kind is None:
        return None
    if snak["snaktype"] != "value":
        return snak["snaktype"], ""
    value = snak["datavalue"]["value"]
    if kind == "item":
        return kind, value["id"]
    if kind == "quantity":
        return kind, {"amount": value["amount"], "unit": value["unit"].rsplit("/", 1)[-1]}
    if kind == "time":
        return kind, {"time": value["time"], "precision": value["precision"]}
    return kind, value


def compact(entity: dict) -> tuple[dict, list[dict]]:
    """An item as its entities row and its claims rows, both without their dates."""
    qid = entity["id"]
    labels = {lang: label["value"] for lang, label in entity.get("labels", {}).items()}
    aliases = {lang: [alias["value"] for alias in group] for lang, group in entity.get("aliases", {}).items()}
    descriptions = {lang: found["value"] for lang, found in entity.get("descriptions", {}).items()}
    row = {
        "qid": qid,
        "lastrevid": entity["lastrevid"],
        "modified": entity.get("modified"),
        "labels": _text(labels),
        "aliases": _text(aliases),
        "descriptions": _text(descriptions),
    }
    claims: dict[str, dict] = {}
    for statement in (statement for group in entity.get("claims", {}).values() for statement in group):
        found = _value(statement["mainsnak"])
        if found is None:
            continue
        value_type, value = found
        qualifiers = {
            prop: kept
            for prop, snaks in statement.get("qualifiers", {}).items()
            if (kept := [pair for pair in map(_value, snaks) if pair])
        }
        content = {
            "property": statement["mainsnak"]["property"],
            "value_type": value_type,
            "value": value if isinstance(value, str) else _text(value),
            "rank": statement["rank"],
            "qualifiers": _text(qualifiers),
        }
        claim_hash = hashlib.sha256(_text(list(content.values())).encode()).hexdigest()
        # Two statements that differ only in their sources are one claim.
        claims.setdefault(claim_hash, {"qid": qid, **content, "claim_hash": claim_hash})
    return row, list(claims.values())


def _fold(state: State, today: date) -> None:
    """Merges the incoming claims and items into the stored ones."""
    day = f"date '{today.isoformat()}'"
    claims, entities = state.table("claims", CLAIMS), state.table("entities", ENTITIES)
    incoming, touched = state.table("claims.incoming"), state.table("entities.incoming")
    old = ", ".join(f'c."{name}"' for name in INCOMING)
    new = ", ".join(f'i."{name}"' for name in INCOMING)
    same = "on i.qid = c.qid and i.claim_hash = c.claim_hash"
    # Seen today: a claim that came in again, or a current claim of an item confirmed unchanged.
    # Claims are written first, so a run that died in between left them dated after their item: hence >=.
    seen = "i.qid is not null or (not t.fetched and c.last_seen >= e.checked_on)"
    # A claim that left and came back starts again, or a value put back after a revert would read as never gone.
    back = "i.qid is not null and c.last_seen < e.checked_on"
    state.write(
        "claims",
        f"select {old}, case when {back} then {day} else c.first_seen end as first_seen, "
        f"case when {seen} then {day} else c.last_seen end as last_seen "
        f"from {claims} as c left join {incoming} as i {same} "
        f"left join {touched} as t on t.qid = c.qid left join {entities} as e on e.qid = c.qid "
        f"union all select {new}, {day}, {day} from {incoming} as i anti join {claims} as c {same}",
    )
    details = ", ".join(f"case when t.fetched then t.{name} else e.{name} end as {name}" for name in DETAILS)
    state.write(
        "entities",
        f"select qid, {details}, case when t.fetched then {day} else e.fetched_on end as fetched_on, "
        f"case when t.fetched is null then e.checked_on else {day} end as checked_on "
        f"from {entities} as e full join {touched} as t using (qid)",
    )


def _save(
    http: Http,
    state: State,
    fetch: Sequence[str],
    confirmed: Sequence[str],
    languages: Sequence[str],
    today: date,
) -> set[str]:
    """Fetches the items and stores them, along with the items confirmed unchanged. Returns the IDs fetched."""
    touched: list[dict] = [{"qid": qid, "fetched": False} for qid in confirmed]

    def claims() -> Iterator[dict]:
        # Claim rows go to disk as they arrive. The item rows are few and wait here.
        for entity in fetch_entities(http, fetch, languages):
            row, found = compact(entity)
            touched.append({**row, "languages": list(languages), "fetched": True})
            yield from found

    try:
        state.write("claims.incoming", claims(), INCOMING)
        state.write("entities.incoming", touched, TOUCHED)
        _fold(state, today)
    finally:
        state.path("claims.incoming").unlink(missing_ok=True)
        state.path("entities.incoming").unlink(missing_ok=True)
    return {row["qid"] for row in touched if row["fetched"]}


def sync_entities(
    http: Http,
    state: State,
    qids: Sequence[str],
    languages: Sequence[str],
    today: date,
    save_every: int = 2000,
) -> dict[str, int]:
    """Brings the items and their claims up to today. Counts the items checked, fetched and gone."""
    stored: dict[str, tuple[int, date, set[str]]] = {}
    if state.exists("entities"):
        rows = state.con.sql(
            f"select qid, lastrevid, checked_on, languages from {state.table('entities')}"
        ).fetchall()
        stored = {qid: (revision, checked, set(held or [])) for qid, revision, checked, held in rows}
    needed = set(_with_shared(languages))
    # A fetch replaces the stored names, so it asks for every language the state holds as well.
    asked = sorted(needed.union(*(held for _, _, held in stored.values())))
    counts = {"checked": 0, "fetched": 0, "gone": 0}
    wanted = list(dict.fromkeys(qids))
    confirmed: list[str] = []
    for start in range(0, len(wanted), save_every):
        chunk = wanted[start : start + save_every]
        fresh = [qid for qid in chunk if qid not in stored]
        # Stored for a profile with other languages: its names in ours were never fetched.
        lacking = [qid for qid in chunk if qid in stored and not needed <= stored[qid][2]]
        # An item already checked today needs no second look: a rerun picks up where the last run died.
        due = [qid for qid in chunk if qid in stored and qid not in lacking and stored[qid][1] < today]
        latest = revisions(http, due)
        unchanged = [qid for qid in due if latest.get(qid) == stored[qid][0]]
        changed = [qid for qid in due if qid in latest and latest[qid] != stored[qid][0]] + lacking
        confirmed += unchanged
        counts["checked"] += len(chunk) - len(fresh) - len(lacking) - len(due) + len(unchanged)
        counts["gone"] += len(due) - len(unchanged) - (len(changed) - len(lacking))
        if fresh or changed:
            came = _save(http, state, fresh + changed, confirmed, asked, today)
            confirmed = []
            counts["checked"] += len(came)
            counts["fetched"] += len(came)
            counts["gone"] += sum(qid not in came for qid in changed)
        log.info("Wikidata items: %s of %s", f"{start + len(chunk):,}", f"{len(wanted):,}")
    if confirmed:
        _save(http, state, [], confirmed, languages, today)
    return counts


def _best(statements: list[dict]) -> list[dict]:
    """The statements of the best rank: the preferred ones if any, else the normal ones."""
    preferred = [statement for statement in statements if statement["rank"] == "preferred"]
    return preferred or [statement for statement in statements if statement["rank"] == "normal"]


def _names(entity: dict, languages: Sequence[str]) -> dict[str, list[str]]:
    """What an item is called in each language: its label, its aliases, then the forms of the label, each once."""
    statements = [statement for prop in FORMS for statement in entity.get("claims", {}).get(prop, [])]
    forms = [
        statement["mainsnak"]["datavalue"]["value"]
        for statement in statements
        if statement["rank"] != "deprecated" and statement["mainsnak"]["snaktype"] == "value"
    ]
    names = {}
    for lang in languages:
        found = [entity.get("labels", {}).get(lang, {}).get("value")]
        found += [alias["value"] for alias in entity.get("aliases", {}).get(lang, [])]
        found += [form["text"] for form in forms if form["language"] == lang]
        if kept := [name for name in dict.fromkeys(found) if name]:
            names[lang] = kept
    return names


def _ref(qid: str, entity: dict, languages: Sequence[str], today: date) -> dict:
    """A refs row. An item that did not come back gets an empty one, or every run would ask for it again."""

    def values(prop: str) -> list:
        snaks = [statement["mainsnak"] for statement in _best(entity.get("claims", {}).get(prop, []))]
        return [snak["datavalue"]["value"] for snak in snaks if snak["snaktype"] == "value"]

    labels = entity.get("labels", {})
    return {
        "qid": qid,
        "label": (labels.get("en") or labels.get("mul") or {}).get("value"),
        "p31": [value["id"] for value in values("P31")],
        "p279": [value["id"] for value in values("P279")],
        "p17": [value["id"] for value in values("P17")],
        "iso2": next(iter(values("P297")), None),
        "names": _text(_names(entity, languages)),
        "languages": list(languages),
        "fetched_on": today,
    }


def sync_refs(
    http: Http,
    state: State,
    today: date,
    extra_properties: Collection[str] = (),
    languages: Sequence[str] = (),
    max_age_days: int = 30,
    depth: int = 4,
) -> None:
    """Stores what later steps read of each item the current claims point at, and of the classes above it.

    Labels are read in English, and names in the languages given as well.
    """
    if not (state.exists("claims") and state.exists("entities")):
        return
    properties = ", ".join(quote(prop) for prop in sorted({*REF_PROPERTIES, *extra_properties}))
    pointed = state.con.sql(
        f"select distinct c.value from {state.table('claims')} as c "
        f"join {state.table('entities')} as e on e.qid = c.qid and e.checked_on = c.last_seen "
        f"where c.value_type = 'item' and c.property in ({properties}) order by 1"
    ).fetchall()
    level = [qid for (qid,) in pointed]
    known: dict[str, tuple[date, list[str], set[str]]] = {}
    if state.exists("refs"):
        stored = state.con.sql(
            f"select qid, fetched_on, p31, p279, languages from {state.table('refs')}"
        ).fetchall()
        known = {
            qid: (fetched, [*(p31 or []), *(p279 or [])], set(held or []))
            for qid, fetched, p31, p279, held in stored
        }
    needed = set(_with_shared(["en", *languages]))
    # A fetch replaces the stored names, so it asks for every language the state holds as well.
    asked = sorted(needed.union(*(held for _, _, held in known.values())))
    oldest = today - timedelta(days=max_age_days)
    for height in range(depth + 1):
        stale = [
            qid for qid in level if qid not in known or known[qid][0] < oldest or not needed <= known[qid][2]
        ]
        for start in range(0, len(stale), SAVE_REFS_EVERY):
            group = stale[start : start + SAVE_REFS_EVERY]
            rows = [
                _ref(qid, found.get(qid, {}), asked, today)
                for batch, found in _batches(http, group, "labels|aliases|claims", asked)
                for qid in batch
            ]
            state.merge("refs", rows, REFS, ["qid"])
            known.update((row["qid"], (today, row["p31"] + row["p279"], set(asked))) for row in rows)
            done = f"{start + len(group):,}"
            log.info("Wikidata references, level %s: %s of %s", height, done, f"{len(stale):,}")
        level = sorted({parent for qid in level for parent in known[qid][1]})
