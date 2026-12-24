import json
from datetime import date

import httpx
import yaml
from helpers import CITY, REF_ROWS, city, client, facts, page, reference, seed, wikimedia
from typer.testing import CliRunner

from trivium import cli
from trivium.state import State

NOW = "2026-12-24T00:00:00Z"
PAGES = [
    page(11, [9, 9, 9], title="الرياض", facts=facts("Q11", P17=["Q851"], **CITY)),
    page(12, [8, 8, 8], ns=14),
    page(13, [7, 7, 7], missing=True),
]


def viewed(tmp_path, pages):
    """A state as `fame` leaves it: page views and QRank, and nothing asked of the wikis yet."""
    state = seed(tmp_path, pages)
    for name in ("pages", "entities", "claims", "refs"):
        state.path(name).unlink()
    return state


def things(tmp_path, monkeypatch, pages, *options, reply=None, now=NOW, **over):
    profile = tmp_path / "profile.yaml"
    profile.write_text(yaml.safe_dump(reference(**over), allow_unicode=True), encoding="utf-8")
    http, sent, _ = client(reply or wikimedia(pages), per_minute=6000)
    monkeypatch.setattr(cli, "make_http", lambda contact, fixtures=None: http)
    args = ["things", "--profile", str(profile), "--state", str(tmp_path / "state"), "--now", now, *options]
    return CliRunner().invoke(cli.app, args), sent


def logged(tmp_path):
    state = State(tmp_path / "state")
    runs = state.con.sql(f"select command, ok, counts from {state.table('runs')}").fetchall()
    return [(command, ok, json.loads(counts)) for command, ok, counts in runs]


def test_things_builds_the_table_from_what_the_sources_say(tmp_path, monkeypatch):
    s = viewed(tmp_path, PAGES)
    result, sent = things(tmp_path, monkeypatch, PAGES)
    assert result.exit_code == 0, result.output
    built = s.con.sql(f"select id, kind, regions, names.ar.name from {s.table('things')}").fetchall()
    assert built == [("wd:Q11", "city", ["SA"], "الرياض")]
    counted = "things: candidates 3, resolved 3, checked 1, fetched 1, gone 0, kept 1, missing-page 1, not-article 1"
    assert counted in result.output.splitlines()
    asked = [r.url.params for r in sent if r.url.host == "www.wikidata.org"]
    items = [(params["ids"], params["languages"]) for params in asked if "info" in params["props"]]
    assert items == [("Q11", "ar|mul")]
    # What the items point at is named in the profile's languages too.
    assert {params["languages"] for params in asked if "info" not in params["props"]} == {"ar|en|mul"}


def test_the_run_is_logged_with_its_counts(tmp_path, monkeypatch):
    viewed(tmp_path, PAGES)
    things(tmp_path, monkeypatch, PAGES)
    _, sent = things(tmp_path, monkeypatch, PAGES)
    first = {
        "candidates": 3,
        "resolved": 3,
        "checked": 1,
        "fetched": 1,
        "gone": 0,
        "kept": 1,
        "missing-page": 1,
        "not-article": 1,
    }
    assert logged(tmp_path) == [
        ("things", True, first),
        ("things", True, {**first, "resolved": 0, "fetched": 0}),
    ]
    assert sent == []


def test_the_two_sizes_can_be_set_for_a_trial_run(tmp_path, monkeypatch):
    pages = [city(11, [9, 9, 9]), city(12, [8, 8, 8]), city(13, [7, 7, 7])]
    viewed(tmp_path, pages)
    result, _ = things(tmp_path, monkeypatch, pages, "--candidates", "2", "--keep", "1")
    assert logged(tmp_path)[0][2] | {"resolved": 2} == {
        "candidates": 2,
        "resolved": 2,
        "checked": 2,
        "fetched": 2,
        "gone": 0,
        "kept": 1,
        "below-cut": 1,
    }
    assert result.exit_code == 0 and "below-cut 1" in result.output


def test_the_build_date_is_the_one_given(tmp_path, monkeypatch):
    s = viewed(tmp_path, PAGES)
    things(tmp_path, monkeypatch, PAGES, now="2027-01-05T00:00:00Z")
    for table, column in [("pages", "resolved_on"), ("entities", "checked_on"), ("refs", "fetched_on")]:
        days = s.con.sql(f"select distinct {column} from {s.table(table)}").fetchall()
        assert days == [(date(2027, 1, 5),)], table


def test_a_rule_on_another_property_gets_its_references(tmp_path, monkeypatch):
    club = page(11, [9, 9, 9], facts=facts("Q11", P641=["Q9000000101"], **CITY))
    refs = [*REF_ROWS, {"qid": "Q9000000101", "label": "beach football", "p279": ["Q2736"]}]
    rule = {"no-football": {"property": "P641", "under": ["Q2736"]}}
    viewed(tmp_path, [club])
    over = {"exclude": ["no-football"], "exclusions": rule}
    result, _ = things(tmp_path, monkeypatch, [club], reply=wikimedia([club], refs), **over)
    assert result.exit_code == 0 and "excluded:no-football 1" in result.output


def test_no_stored_month_ends_in_one_line(tmp_path, monkeypatch):
    result, sent = things(tmp_path, monkeypatch, PAGES)
    assert result.exit_code == 1 and "things failed" in result.output and "trivium fame" in result.output
    assert "Traceback" not in result.output and sent == []


def test_a_source_that_fails_ends_in_one_line_and_a_logged_run(tmp_path, monkeypatch):
    good = wikimedia(PAGES)

    def reply(request):
        return httpx.Response(500) if request.url.host == "www.wikidata.org" else good(request)

    viewed(tmp_path, PAGES)
    result, _ = things(tmp_path, monkeypatch, PAGES, reply=reply)
    assert result.exit_code == 1 and "things failed" in result.output and "Traceback" not in result.output
    assert logged(tmp_path) == [("things", False, {"candidates": 3, "resolved": 3})]


def test_an_unknown_rule_is_refused_before_anything_is_asked(tmp_path, monkeypatch):
    viewed(tmp_path, PAGES)
    result, sent = things(tmp_path, monkeypatch, PAGES, exclude=["adult", "nonsense"])
    assert result.exit_code == 2 and "no exclusion rule named: nonsense" in result.output
    assert sent == [] and not State(tmp_path / "state").exists("candidates")
