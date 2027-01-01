import copy
import json
from datetime import date

import httpx
import pytest
from helpers import client

from trivium.http import HttpError, MwError
from trivium.sources.wikidata import REFS, compact, fetch_entities, revisions, sync_entities, sync_refs
from trivium.state import State

D1, D2 = date(2026, 12, 24), date(2026, 12, 31)


def claim(prop, datatype, value=None, rank="normal", snaktype="value", qualifiers=None):
    snak = {"snaktype": snaktype, "property": prop, "datatype": datatype}
    if value is not None:
        snak["datavalue"] = {"value": value}
    statement = {"mainsnak": snak, "type": "statement", "rank": rank}
    return {**statement, **({"qualifiers": qualifiers} if qualifiers else {})}


def item(prop, qid, **kw):
    return claim(prop, "wikibase-item", {"id": qid}, **kw)


ENTITY = {
    "id": "Q9000000002",
    "lastrevid": 100,
    "modified": "2026-12-20T10:00:00Z",
    "labels": {
        "ar": {"language": "ar", "value": "شخص تجريبي"},
        "mul": {"language": "mul", "value": "Test Person"},
    },
    "aliases": {"ar": [{"language": "ar", "value": "تجريبي"}]},
    "descriptions": {"ar": {"language": "ar", "value": "لاعب كرة قدم تجريبي"}},
    "claims": {
        "P31": [item("P31", "Q5")],
        "P106": [item("P106", "Q937857"), item("P106", "Q33999", rank="deprecated")],
        "P569": [claim("P569", "time", {"time": "+1987-06-24T00:00:00Z", "precision": 11, "timezone": 0})],
        "P570": [claim("P570", "time", snaktype="somevalue")],
        "P2048": [
            claim("P2048", "quantity", {"amount": "+170", "unit": "http://www.wikidata.org/entity/Q174728"})
        ],
        "P18": [claim("P18", "commonsMedia", "Test Person 2022.jpg")],
        "P373": [claim("P373", "string", "Test Person")],
        "P646": [claim("P646", "external-id", "/m/0test")],
    },
}
QID = ENTITY["id"]


def thing(qid, rev=1, **claims):
    """An item whose claims are item values: thing("Q1", P31=["Q5"])."""
    values = {prop: [item(prop, value) for value in values] for prop, values in claims.items()}
    return {"id": qid, "lastrevid": rev, "modified": "2026-12-20T10:00:00Z", "claims": values}


def ref(qid, label, lang="en", **claims):
    return {**thing(qid, **claims), "labels": {lang: {"language": lang, "value": label}}}


def form(prop, text, lang, **kw):
    """A female or male form of an item's label."""
    return claim(prop, "monolingualtext", {"text": text, "language": lang}, **kw)


def wikidata(*entities):
    """A fake wbgetentities. An ID it does not hold gets the error the real API gives an ID that cannot be an item's."""
    held = {entity["id"]: entity for entity in entities}

    def reply(request):
        ids = request.url.params["ids"].split("|")
        for qid in ids:
            if qid not in held:
                return httpx.Response(
                    200, json={"error": {"code": "no-such-entity", "id": qid, "info": "none"}}
                )
        return httpx.Response(200, json={"entities": {qid: held[qid] for qid in ids}, "success": 1})

    return reply


def dies_on(request_number, reply):
    seen = [0]

    def wrapped(request):
        seen[0] += 1
        return httpx.Response(400) if seen[0] >= request_number else reply(request)

    return wrapped


def cut_to(limit, reply):
    """Answers as `reply` does, with only the first `limit` items: what the API does to a reply too large."""
    note = (
        "This result was truncated because it would otherwise be larger than the limit of 12,582,912 bytes."
    )

    def wrapped(request):
        data = reply(request).json()
        entities = data.get("entities", {})
        if len(entities) > limit:
            data = {
                "warnings": {"result": {"*": note}},
                "entities": dict(list(entities.items())[:limit]),
                "success": 1,
            }
        return httpx.Response(200, json=data)

    return wrapped


def sync(state, day, *entities, qids=None, reply=None, languages=("ar",), **kw):
    """Syncs against a fake holding `entities`. Returns the counts and the requests sent."""
    h, sent, _ = client(reply or wikidata(*entities), per_minute=6000)
    wanted = qids or [entity["id"] for entity in entities]
    return sync_entities(h, state, wanted, languages, day, **kw), sent


def refs_sync(state, day, *entities, reply=None, **kw):
    h, sent, _ = client(reply or wikidata(*entities), per_minute=6000)
    sync_refs(h, state, day, **kw)
    return sent


def claims_of(state, columns="property, value, first_seen, last_seen"):
    return state.con.sql(f"select {columns} from {state.table('claims')} order by all").fetchall()


def refs_of(state, columns="qid, label, p31, p279, p17, iso2"):
    return state.con.sql(f"select {columns} from {state.table('refs')} order by all").fetchall()


def ids_asked(sent):
    return [request.url.params["ids"].split("|") for request in sent]


def test_compact_keeps_what_later_steps_need():
    row, claims = compact(ENTITY)
    assert (row["qid"], row["lastrevid"], row["modified"]) == ("Q9000000002", 100, "2026-12-20T10:00:00Z")
    assert json.loads(row["labels"]) == {"ar": "شخص تجريبي", "mul": "Test Person"}
    assert json.loads(row["aliases"]) == {"ar": ["تجريبي"]}
    assert json.loads(row["descriptions"]) == {"ar": "لاعب كرة قدم تجريبي"}
    by = {(c["property"], c["value_type"]): c for c in claims}
    assert {c["property"] for c in claims} == {"P31", "P106", "P569", "P570", "P2048", "P18"}
    assert json.loads(by[("P569", "time")]["value"]) == {"time": "+1987-06-24T00:00:00Z", "precision": 11}
    assert json.loads(by[("P2048", "quantity")]["value"]) == {"amount": "+170", "unit": "Q174728"}
    assert (
        by[("P18", "media")]["value"] == "Test Person 2022.jpg" and by[("P570", "somevalue")]["value"] == ""
    )
    assert by[("P31", "item")]["value"] == "Q5" and by[("P31", "item")]["qid"] == "Q9000000002"
    occupations = sorted((c["value"], c["rank"]) for c in claims if c["property"] == "P106")
    assert occupations == [("Q33999", "deprecated"), ("Q937857", "normal")]


def test_a_quantity_with_no_unit_and_a_claim_of_no_value():
    entity = thing("Q1")
    entity["claims"] = {
        "P1082": [claim("P1082", "quantity", {"amount": "+35", "unit": "1"})],
        "P40": [claim("P40", "wikibase-item", snaktype="novalue")],
    }
    _, claims = compact(entity)
    by = {c["property"]: (c["value_type"], c["value"]) for c in claims}
    assert by == {"P1082": ("quantity", '{"amount":"+35","unit":"1"}'), "P40": ("novalue", "")}


def test_qualifiers_are_kept_compact_with_sorted_keys():
    entity = thing("Q1")
    qualifiers = {
        "P642": [
            {
                "snaktype": "value",
                "property": "P642",
                "datatype": "wikibase-item",
                "datavalue": {"value": {"id": "Q5"}},
            }
        ],
        "P580": [
            {
                "snaktype": "value",
                "property": "P580",
                "datatype": "time",
                "datavalue": {"value": {"time": "+2005-00-00T00:00:00Z", "precision": 9, "timezone": 0}},
            }
        ],
        "P1545": [
            {"snaktype": "value", "property": "P1545", "datatype": "string", "datavalue": {"value": "3"}}
        ],
    }
    entity["claims"] = {"P54": [item("P54", "Q7156", qualifiers=qualifiers)]}
    _, [stored] = compact(entity)
    assert stored["qualifiers"] == (
        '{"P580":[["time",{"precision":9,"time":"+2005-00-00T00:00:00Z"}]],"P642":[["item","Q5"]]}'
    )
    _, [plain] = compact(thing("Q1", P54=["Q7156"]))
    assert plain["qualifiers"] == "{}" and plain["claim_hash"] != stored["claim_hash"]


def test_claim_hash_follows_the_content():
    _, first = compact(ENTITY)
    _, again = compact(copy.deepcopy(ENTITY))
    assert [c["claim_hash"] for c in first] == [c["claim_hash"] for c in again]
    assert len({c["claim_hash"] for c in first}) == len(first)
    changed = copy.deepcopy(ENTITY)
    changed["claims"]["P2048"][0]["mainsnak"]["datavalue"]["value"]["amount"] = "+171"
    _, after = compact(changed)
    moved = [a["property"] for a, b in zip(first, after, strict=True) if a["claim_hash"] != b["claim_hash"]]
    assert moved == ["P2048"]


def test_what_tells_two_claims_apart():
    def claims_of_one(*statements):
        entity = thing("Q1")
        entity["claims"] = {"P570": list(statements)}
        return compact(entity)[1]

    unknown = claim("P570", "time", snaktype="somevalue")
    assert len(compact(thing("Q1", P17=["Q851"], P27=["Q851"]))[1]) == 2
    assert len(claims_of_one(unknown, claim("P570", "time", snaktype="novalue"))) == 2
    assert len(claims_of_one(unknown, claim("P570", "time", snaktype="somevalue", rank="deprecated"))) == 2


def test_a_claim_entered_twice_is_one_row():
    _, claims = compact(thing("Q1", P31=["Q5", "Q5"]))
    assert len(claims) == 1


def test_revisions_reads_lastrevid():
    reply = {"entities": {"Q615": {"id": "Q615", "lastrevid": 2585929799}}, "success": 1}
    h, sent, _ = client([httpx.Response(200, json=reply)], per_minute=6000)
    assert revisions(h, ["Q615"]) == {"Q615": 2585929799}
    assert sent[0].url.params["props"] == "info" and sent[0].url.params["action"] == "wbgetentities"
    assert sent[0].url.host == "www.wikidata.org"


def test_fifty_ids_a_request():
    held = [thing(f"Q{n}", rev=n) for n in range(1, 121)]
    h, sent, _ = client(wikidata(*held), per_minute=6000)
    found = revisions(h, [entity["id"] for entity in held])
    assert len(found) == 120 and found["Q120"] == 120
    assert [len(ids) for ids in ids_asked(sent)] == [50, 50, 20]


def test_no_such_entity_drops_the_id_and_retries():
    replies = [
        httpx.Response(200, json={"error": {"code": "no-such-entity", "id": "Q999999999999"}}),
        httpx.Response(200, json={"entities": {"Q615": {"id": "Q615", "lastrevid": 7}}}),
    ]
    h, sent, _ = client(replies, per_minute=6000)
    assert revisions(h, ["Q615", "Q999999999999"]) == {"Q615": 7}
    assert sent[1].url.params["ids"] == "Q615"


def test_a_valid_id_with_no_item_is_left_out():
    # The live reply of 2026-12-24: an ID that parses but names no item does not fail the request.
    gone = {"id": "Q2147483000", "missing": ""}
    reply = {"entities": {"Q615": {"id": "Q615", "lastrevid": 7}, "Q2147483000": gone}, "success": 1}
    h, _, _ = client([httpx.Response(200, json=reply)], per_minute=6000)
    assert revisions(h, ["Q615", "Q2147483000"]) == {"Q615": 7}


@pytest.mark.parametrize(
    "error",
    [{"code": "badvalue", "id": "Q615"}, {"code": "no-such-entity"}, {"code": "no-such-entity", "id": "Q7"}],
)
def test_an_error_it_cannot_act_on_is_raised(error):
    h, sent, _ = client([httpx.Response(200, json={"error": error})], per_minute=6000)
    with pytest.raises(MwError):
        revisions(h, ["Q615"])
    assert len(sent) == 1


def test_a_reply_cut_short_is_asked_for_the_rest():
    # Live on 2026-12-24: 50 large items asked, 39 answered whole, and only a warning to say so.
    held = [thing(f"Q{n}", rev=n) for n in range(1, 6)]
    h, sent, _ = client(cut_to(2, wikidata(*held)), per_minute=6000)
    assert revisions(h, ["Q1", "Q2", "Q3", "Q4", "Q5"]) == {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4, "Q5": 5}
    assert ids_asked(sent) == [["Q1", "Q2", "Q3", "Q4", "Q5"], ["Q3", "Q4", "Q5"], ["Q5"]]


def test_a_reply_with_none_of_the_items_asked_fails():
    other = {"entities": {"Q1": {"id": "Q1", "lastrevid": 7}}, "success": 1}
    h, sent, _ = client(lambda request: httpx.Response(200, json=other), per_minute=6000)
    with pytest.raises(HttpError, match="none of the items asked"):
        revisions(h, ["Q615"])
    assert len(sent) == 1


def test_a_merged_item_is_kept_under_the_id_asked():
    # The live reply of 2026-12-24 for Q13165295, which was merged into Q1.
    merged = {
        "lastrevid": 2586441099,
        "redirects": {"from": "Q13165295", "to": "Q1"},
        "type": "item",
        "id": "Q1",
    }
    reply = {"entities": {"Q13165295": merged}, "success": 1}
    h, _, _ = client([httpx.Response(200, json=reply), httpx.Response(200, json=reply)], per_minute=6000)
    assert revisions(h, ["Q13165295"]) == {"Q13165295": 2586441099}
    [entity] = fetch_entities(h, ["Q13165295"], ["ar"])
    assert entity["id"] == "Q13165295"


def test_languages_always_include_the_shared_label():
    h, sent, _ = client(wikidata(thing("Q615")), per_minute=6000)
    list(fetch_entities(h, ["Q615"], ["ar"]))
    assert sent[0].url.params["languages"] == "ar|mul"
    assert sent[0].url.params["props"] == "info|labels|aliases|descriptions|claims"


def test_a_new_item_skips_the_revision_request(tmp_path):
    s = State(tmp_path)
    counts, sent = sync(s, D1, ENTITY)
    assert counts == {"checked": 1, "fetched": 1, "gone": 0}
    assert len(sent) == 1 and "claims" in sent[0].url.params["props"]
    stored = s.con.sql(f"select * from {s.table('entities')}").fetchall()
    assert stored == [
        (
            "Q9000000002",
            100,
            "2026-12-20T10:00:00Z",
            '{"ar":"شخص تجريبي","mul":"Test Person"}',
            '{"ar":["تجريبي"]}',
            '{"ar":"لاعب كرة قدم تجريبي"}',
            ["ar", "mul"],
            D1,
            D1,
        )
    ]
    assert claims_of(s, "count(*), min(first_seen), max(last_seen)") == [(7, D1, D1)]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["claims.parquet", "entities.parquet"]


def test_an_unchanged_item_is_not_fetched_again(tmp_path):
    s = State(tmp_path)
    sync(s, D1, ENTITY)
    counts, sent = sync(s, D2, ENTITY)
    assert counts == {"checked": 1, "fetched": 0, "gone": 0}
    assert [request.url.params["props"] for request in sent] == ["info"]
    assert claims_of(s, "count(*), min(first_seen), max(first_seen), min(last_seen)") == [(7, D1, D1, D2)]
    kept = s.con.sql(f"select descriptions, fetched_on, checked_on from {s.table('entities')}").fetchall()
    assert kept == [('{"ar":"لاعب كرة قدم تجريبي"}', D1, D2)]


def test_an_item_checked_today_is_left_alone(tmp_path):
    s = State(tmp_path)
    sync(s, D1, ENTITY)
    counts, sent = sync(s, D1, ENTITY)
    assert counts == {"checked": 1, "fetched": 0, "gone": 0} and sent == []


def test_a_run_dated_before_the_last_one_changes_nothing(tmp_path):
    s = State(tmp_path)
    sync(s, D2, ENTITY)
    counts, sent = sync(s, D1, ENTITY)
    assert counts == {"checked": 1, "fetched": 0, "gone": 0} and sent == []
    assert claims_of(s, "distinct first_seen, last_seen") == [(D2, D2)]


def test_an_item_asked_twice_is_synced_once(tmp_path):
    s = State(tmp_path)
    counts, sent = sync(s, D1, ENTITY, qids=[QID, QID], save_every=1)
    assert counts == {"checked": 1, "fetched": 1, "gone": 0} and ids_asked(sent) == [[QID]]


def test_confirmations_wait_for_the_next_save(tmp_path):
    s = State(tmp_path)
    old = [thing(f"Q{n}", P31=["Q5"]) for n in (1, 2, 3)]
    sync(s, D1, *old)
    counts, _ = sync(s, D2, *old[:2], thing("Q3", rev=2, P31=["Q5"]), save_every=2)
    assert counts == {"checked": 3, "fetched": 1, "gone": 0}
    assert s.con.sql(f"select distinct checked_on from {s.table('entities')}").fetchall() == [(D2,)]
    assert claims_of(s, "distinct last_seen") == [(D2,)]


def test_a_changed_value_starts_a_new_history(tmp_path):
    s = State(tmp_path)
    sync(s, D1, ENTITY)
    changed = copy.deepcopy(ENTITY)
    changed["lastrevid"] = 101
    changed["claims"]["P106"][0] = item("P106", "Q177220")
    counts, sent = sync(s, D2, changed)
    assert counts == {"checked": 1, "fetched": 1, "gone": 0}
    asked = [request.url.params["props"] for request in sent]
    assert asked == ["info", "info|labels|aliases|descriptions|claims"]
    history = {value: (first, last) for prop, value, first, last in claims_of(s) if prop in ("P31", "P106")}
    assert history == {
        "Q5": (D1, D2),
        "Q33999": (D1, D2),
        "Q937857": (D1, D1),
        "Q177220": (D2, D2),
    }
    assert s.con.sql(f"select lastrevid, fetched_on, checked_on from {s.table('entities')}").fetchall() == [
        (101, D2, D2)
    ]


def test_a_claim_that_left_does_not_come_back_on_a_quiet_week(tmp_path):
    s = State(tmp_path)
    sync(s, D1, ENTITY)
    changed = copy.deepcopy(ENTITY)
    changed["lastrevid"] = 101
    del changed["claims"]["P18"]
    sync(s, D2, changed)
    sync(s, date(2027, 1, 7), changed)
    last_seen = dict(claims_of(s, "property, last_seen"))
    assert last_seen["P18"] == D1 and last_seen["P31"] == date(2027, 1, 7)


def test_a_claim_that_comes_back_starts_its_history_again(tmp_path):
    s = State(tmp_path)
    sync(s, D1, ENTITY)
    without, back = copy.deepcopy(ENTITY), copy.deepcopy(ENTITY)
    without["lastrevid"], back["lastrevid"] = 101, 102
    del without["claims"]["P18"]
    sync(s, D2, without)
    d3 = date(2027, 1, 7)
    sync(s, d3, back)
    seen = {prop: (first, last) for prop, _, first, last in claims_of(s)}
    assert seen["P18"] == (d3, d3) and seen["P31"] == (D1, d3)


def test_an_item_stored_without_a_language_is_fetched_again(tmp_path):
    s = State(tmp_path)
    sync(s, D1, ENTITY)
    # The same day, so the revision is not asked: the item is fetched for the language alone.
    counts, sent = sync(s, D1, ENTITY, languages=["en"])
    assert counts == {"checked": 1, "fetched": 1, "gone": 0}
    # What the first profile reads is kept.
    assert [request.url.params["languages"] for request in sent] == ["ar|en|mul"]
    counts, sent = sync(s, D1, ENTITY)
    assert counts == {"checked": 1, "fetched": 0, "gone": 0} and sent == []


def test_claims_saved_ahead_of_their_item_still_advance(tmp_path):
    # A run that died between the two tables leaves claims dated after their item.
    s = State(tmp_path)
    sync(s, D1, ENTITY)
    s.write("claims", f"select * replace (date '2026-12-27' as last_seen) from {s.table('claims')}")
    sync(s, D2, ENTITY)
    assert claims_of(s, "distinct last_seen") == [(D2,)]


def test_a_sync_that_died_resumes(tmp_path):
    s = State(tmp_path)
    held = [thing(f"Q{n}", P31=["Q5"]) for n in range(1, 61)]
    with pytest.raises(HttpError):
        sync(s, D1, *held, reply=dies_on(2, wikidata(*held)), save_every=50)
    assert s.con.sql(f"select count(*) from {s.table('entities')}").fetchall() == [(50,)]
    counts, sent = sync(s, D1, *held, save_every=50)
    assert counts == {"checked": 60, "fetched": 10, "gone": 0}
    assert ids_asked(sent) == [[f"Q{n}" for n in range(51, 61)]]
    assert claims_of(s, "count(*), count(distinct qid)") == [(60, 60)]


def test_an_item_that_is_gone_is_counted(tmp_path):
    s = State(tmp_path)
    sync(s, D1, ENTITY, thing("Q7", P31=["Q5"]))
    counts, _ = sync(s, D2, ENTITY, qids=[QID, "Q7"])
    assert counts == {"checked": 1, "fetched": 0, "gone": 1}
    assert s.con.sql(f"select qid, checked_on from {s.table('entities')} order by qid").fetchall() == [
        ("Q7", D1),
        ("Q9000000002", D2),
    ]
    assert claims_of(s, "qid, last_seen")[0] == ("Q7", D1)


def test_an_item_that_goes_between_the_two_requests_is_gone(tmp_path):
    s = State(tmp_path)
    sync(s, D1, ENTITY)

    def reply(request):
        found = (
            {"id": QID, "lastrevid": 101}
            if request.url.params["props"] == "info"
            else {"id": QID, "missing": ""}
        )
        return httpx.Response(200, json={"entities": {QID: found}})

    counts, sent = sync(s, D2, qids=[QID], reply=reply)
    assert counts == {"checked": 0, "fetched": 0, "gone": 1} and len(sent) == 2
    assert s.con.sql(f"select lastrevid, checked_on from {s.table('entities')}").fetchall() == [(100, D1)]


def test_refs_walk_up_the_subclasses(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q110571169"]))
    held = [ref("Q110571169", "city in Saudi Arabia", P279=["Q515"]), ref("Q515", "city")]
    refs_sync(s, D1, *held)
    assert refs_of(s) == [
        ("Q110571169", "city in Saudi Arabia", [], ["Q515"], [], None),
        ("Q515", "city", [], [], [], None),
    ]
    assert refs_of(s, "distinct fetched_on") == [(D1,)]


def test_refs_ask_in_english_and_the_languages_given(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q515"]))
    [request] = refs_sync(s, D1, ref("Q515", "city"), languages=["ar"])
    assert request.url.params["props"] == "labels|aliases|claims"
    assert request.url.params["languages"] == "ar|en|mul"


def test_refs_keep_the_names_of_each_language(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P106=["Q33999"]))
    actor = ref("Q33999", "actor")
    actor["labels"]["ar"] = {"language": "ar", "value": "ممثل"}
    actor["aliases"] = {"en": [{"language": "en", "value": "thespian"}]}
    actor["claims"] = {
        "P2521": [
            form("P2521", "actress", "en"),
            form("P2521", "ممثلة", "ar"),
            form("P2521", "actrice", "fr"),
            form("P2521", "actoress", "en", rank="deprecated"),
            claim("P2521", "monolingualtext", snaktype="somevalue"),
        ],
        "P3321": [form("P3321", "actor", "en")],
    }
    refs_sync(s, D1, actor, languages=["ar"])
    [(names, languages)] = refs_of(s, "names, languages")
    # The label, the aliases, then the female and male forms of the label, each once.
    assert json.loads(names) == {"ar": ["ممثل", "ممثلة"], "en": ["actor", "thespian", "actress"]}
    assert languages == ["ar", "en", "mul"]


def test_a_ref_stored_without_a_language_is_fetched_again(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q515"]))
    refs_sync(s, D1, ref("Q515", "city"), languages=["ar"])
    assert refs_sync(s, D1, ref("Q515", "city"), languages=["ar"]) == []
    [request] = refs_sync(s, D1, ref("Q515", "city"), languages=["fr"])
    # What the first profile reads is kept.
    assert request.url.params["languages"] == "ar|en|fr|mul"


def test_refs_read_the_country_code(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P17=["Q851"]))
    country = ref("Q851", "Saudi Arabia", P31=["Q3624078"], P17=["Q851"])
    country["claims"]["P297"] = [claim("P297", "external-id", "SA")]
    refs_sync(s, D1, country, ref("Q3624078", "sovereign state"))
    assert refs_of(s)[1] == ("Q851", "Saudi Arabia", ["Q3624078"], [], ["Q851"], "SA")


def test_refs_fall_back_to_the_shared_label(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q5", "Q515"]))
    both = ref("Q5", "human")
    both["labels"]["mul"] = {"language": "mul", "value": "Homo sapiens"}
    refs_sync(s, D1, both, ref("Q515", "City", lang="mul"))
    assert refs_of(s, "qid, label") == [("Q5", "human"), ("Q515", "City")]


def test_refs_follow_a_property_a_rule_names(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P641=["Q2736"]))
    assert refs_sync(s, D1, ref("Q2736", "association football")) == []
    sent = refs_sync(s, D1, ref("Q2736", "association football"), extra_properties=["P641"])
    assert ids_asked(sent) == [["Q2736"]]
    assert refs_of(s, "qid, label") == [("Q2736", "association football")]


def test_refs_follow_what_a_season_is_a_season_of(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P3450=["Q255633"]))
    assert ids_asked(refs_sync(s, D1, ref("Q255633", "Saudi Pro League"))) == [["Q255633"]]


def test_refs_stay_fresh_for_a_month(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q515"]))
    refs_sync(s, D1, ref("Q515", "city"))
    assert refs_sync(s, date(2027, 1, 23), ref("Q515", "city")) == []
    assert len(refs_sync(s, date(2027, 1, 24), ref("Q515", "town"))) == 1
    assert refs_of(s, "qid, label, fetched_on") == [("Q515", "town", date(2027, 1, 24))]


def test_a_ref_that_is_gone_is_not_asked_on_every_run(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q404", "Q515"]))
    refs_sync(s, D1, ref("Q515", "city"))
    assert refs_of(s, "qid, label") == [("Q404", None), ("Q515", "city")]
    assert refs_sync(s, D2, ref("Q515", "city")) == []


def test_refs_stop_at_the_depth(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q10"]))
    chain = [ref(f"Q{n}", f"level {n}", P279=[f"Q{n + 1}"]) for n in range(10, 20)]
    refs_sync(s, D1, *chain, depth=2)
    assert refs_of(s, "qid") == [("Q10",), ("Q11",), ("Q12",)]


def test_a_loop_of_subclasses_ends(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q10"]))
    sent = refs_sync(s, D1, ref("Q10", "a", P279=["Q11"]), ref("Q11", "b", P279=["Q10"]))
    assert ids_asked(sent) == [["Q10"], ["Q11"]]


def test_refs_come_from_current_claims_only(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q10"]))
    sync(s, D2, thing("Q1", rev=2, P31=["Q20"]))
    sent = refs_sync(s, D2, ref("Q10", "old"), ref("Q20", "new"))
    assert ids_asked(sent) == [["Q20"]]


def test_refs_with_nothing_stored_do_nothing(tmp_path):
    s = State(tmp_path)
    assert refs_sync(s, D1) == []
    assert not s.exists("refs")


def test_a_claim_with_no_known_value_names_no_ref(tmp_path):
    s = State(tmp_path)
    entity = thing("Q1")
    entity["claims"] = {"P31": [claim("P31", "wikibase-item", snaktype="somevalue")]}
    sync(s, D1, entity)
    assert refs_sync(s, D1) == []


def test_refs_read_the_best_rank_only(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P17=["Q30"]))
    country = ref("Q30", "a country")
    country["claims"] = {
        "P31": [claim("P31", "wikibase-item", snaktype="somevalue")],
        "P279": [item("P279", "Q6256"), item("P279", "Q999", rank="deprecated")],
        "P17": [item("P17", "Q30", rank="preferred"), item("P17", "Q161885")],
        "P297": [claim("P297", "external-id", "ZZ"), claim("P297", "external-id", "US", rank="preferred")],
    }
    refs_sync(s, D1, country, ref("Q6256", "country"))
    assert refs_of(s) == [
        ("Q30", "a country", [], ["Q6256"], ["Q30"], "US"),
        ("Q6256", "country", [], [], [], None),
    ]


def test_a_dead_refs_sync_keeps_what_it_saved(tmp_path):
    s = State(tmp_path)
    classes = [f"Q{n}" for n in range(1000, 2100)]
    sync(s, D1, thing("Q1", P31=classes))
    held = [ref(qid, "a class") for qid in classes]
    h, _, _ = client(dies_on(22, wikidata(*held)), per_minute=6000)
    with pytest.raises(HttpError):
        sync_refs(h, s, D1)
    assert refs_of(s, "count(*), max(qid)") == [(1000, "Q1999")]
    assert [len(ids) for ids in ids_asked(refs_sync(s, D1, *held))] == [50, 50]


def test_refs_stored_without_classes_have_none(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q515"]))
    s.write("refs", [{"qid": "Q515", "label": "city", "languages": ["en", "mul"], "fetched_on": D1}], REFS)
    assert refs_sync(s, D1) == []


def test_a_cut_reply_leaves_no_ref_empty(tmp_path):
    s = State(tmp_path)
    sync(s, D1, thing("Q1", P31=["Q10", "Q11", "Q12"]))
    held = [ref(f"Q{n}", f"class {n}") for n in (10, 11, 12)]
    refs_sync(s, D1, reply=cut_to(1, wikidata(*held)))
    assert refs_of(s, "qid, label") == [("Q10", "class 10"), ("Q11", "class 11"), ("Q12", "class 12")]
