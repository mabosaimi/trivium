import json
import shutil
from pathlib import Path

import httpx
import pytest
from helpers import read_jsonl
from typer.testing import CliRunner

from trivium.cli import app
from trivium.fixtures import FixtureTransport
from trivium.state import State


def run(tmp_path, profile="fixtures/profile-ar.yaml", fixtures="fixtures", now="2026-12-24T00:00:00Z"):
    places = ["--state", str(tmp_path / "state"), "--out", str(tmp_path / "out"), "--fixtures", str(fixtures)]
    result = CliRunner().invoke(app, ["run", "--profile", profile, *places, "--now", now])
    return result, sorted((tmp_path / "out").glob("release-*"))


def test_the_arabic_release(tmp_path):
    result, [folder] = run(tmp_path)
    assert result.exit_code == 0 and "release 0001" in result.output
    things = read_jsonl(folder / "things.jsonl.gz")
    ids = [t["id"] for t in things]
    by = {t["id"]: t for t in things}
    assert ids == [
        "wd:Q851",
        "wd:Q11571",
        "wd:Q3692",
        "wd:Q73965",
        "wd:Q76796",
        "wd:Q79",
        "wd:Q615",
        "wd:Q353690",
        "wd:Q8682",
        "wd:Q44578",
        "wd:Q7687159",
        "wd:Q305177",
    ]
    assert things[0]["fame"] == 1.0 and by["wd:Q305177"]["fame_parts"]["views"] == 14000
    assert by["wd:Q11571"]["regions"] == ["PT", "SA"] and by["wd:Q11571"]["fame_parts"]["home"] is True
    abdu = by["wd:Q76796"]["names"]["ar"]
    assert abdu["name"] == "محمد عبده" and "فنان العرب" in abdu["accept"]
    assert by["wd:Q44578"]["names"]["ar"]["name"] == "تيتانيك"
    assert (by["wd:Q353690"]["kind"], by["wd:Q305177"]["kind"]) == ("actor", "businessperson")
    assert by["wd:Q76796"]["fame_parts"]["raw"] == pytest.approx(4.658539, abs=1e-4)


def test_a_mirror_in_the_environment_does_not_reach_the_offline_run(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIVIUM_DUMPS", "https://mirror.example/wikimedia")
    result, _ = run(tmp_path)
    assert result.exit_code == 0, result.output


def test_why_each_candidate_was_dropped(tmp_path):
    run(tmp_path)
    s = State(tmp_path / "state")
    by_item = dict(
        s.con.sql(f"select qid, reason from {s.table('dropped')} where qid is not null").fetchall()
    )
    assert by_item == {
        "Q84": "below-cut",
        "Q26876": "below-cut",
        "Q25752879": "category-not-listed",
        "Q149892": "excluded:adult-words",
        "Q82545": "excluded:adult-words",
        "Q101081443": "unmapped-kind",
        "Q5296": "internal",
        "Q9000000001": "excluded:adult",
        "Q9000000004": "not-article",
        "Q9000000005": "automated",
    }
    by_page = dict(
        s.con.sql(f"select page_id, reason from {s.table('dropped')} where qid is null").fetchall()
    )
    assert by_page == {990000001: "no-item", 990000002: "missing-page"}


def test_the_pool_fills_a_short_category(tmp_path):
    _, [folder] = run(tmp_path)
    pool = [i["item"] for i in read_jsonl(folder / "pools" / "names.jsonl.gz")]
    # The best film-tv name came in and the lightest footballer went out.
    assert len(pool) == 7 and "wd:Q353690" in pool and "wd:Q615" not in pool
    sheet = (tmp_path / "out" / "review-0001.md").read_text(encoding="utf-8")
    assert "## Kinds to map next" in sheet and "-0.00" not in sheet


def test_two_fresh_runs_are_identical(tmp_path):
    (_, [a]), (_, [b]) = run(tmp_path / "a"), run(tmp_path / "b")
    assert (a / "things.jsonl.gz").read_bytes() == (b / "things.jsonl.gz").read_bytes()
    assert (a / "manifest.json").read_bytes() == (b / "manifest.json").read_bytes()


def test_a_second_run_fetches_nothing_and_releases_nothing(tmp_path):
    run(tmp_path)
    result, folders = run(tmp_path)
    assert result.exit_code == 0 and "unchanged since release 0001" in result.output and len(folders) == 1
    s = State(tmp_path / "state")
    runs = s.con.sql(f"select counts from {s.table('runs')} where command = 'things'").fetchall()
    assert [json.loads(counts)["fetched"] for (counts,) in runs] == [21, 0]


def test_the_english_release(tmp_path):
    _, [folder] = run(tmp_path, "fixtures/profile-en.yaml")
    by = {t["id"]: t for t in read_jsonl(folder / "things.jsonl.gz")}
    assert len(by) == 8 and all(t["names"]["en"]["name"] for t in by.values())
    # It has no English label: the page title names it.
    assert by["wd:Q44578"]["names"]["en"]["name"] == "Titanic"
    assert by["wd:Q615"]["names"]["en"]["name"] == "Lionel Messi"
    assert "Real Madrid Club de Fútbol" in by["wd:Q8682"]["names"]["en"]["accept"]


def test_a_cut_short_month_stops_the_run(tmp_path):
    fixtures = tmp_path / "fixtures"
    shutil.copytree("fixtures", fixtures)
    month = fixtures / "dumps" / "pageviews-202610-user.bz2"
    month.write_bytes(month.read_bytes()[: month.stat().st_size // 2])
    result, folders = run(tmp_path, fixtures=fixtures)
    assert result.exit_code != 0 and "2026-10" in result.output and folders == []
    assert "Traceback" not in result.output


def test_a_month_that_is_not_out_yet_is_skipped(tmp_path):
    result, [folder] = run(tmp_path, now="2027-01-05")
    assert result.exit_code == 0 and "2026-12 is not out yet." in result.output.splitlines()
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["fame_months"] == ["2026-10", "2026-11"]


def test_a_url_outside_the_fixtures_is_an_error():
    with pytest.raises(LookupError, match=r"example\.org"):
        httpx.Client(transport=FixtureTransport(Path("fixtures"))).get("https://example.org/")


def test_the_fixtures_answer_as_wikidata_does():
    web = httpx.Client(transport=FixtureTransport(Path("fixtures")))
    ask = {"action": "wbgetentities", "format": "json"}
    url = "https://www.wikidata.org/w/api.php"
    # Only what was asked for comes back, so code that reads more than it asks fails here as it would live.
    asked = {**ask, "ids": "Q851", "props": "labels|descriptions", "languages": "en"}
    item = web.get(url, params=asked).json()["entities"]["Q851"]
    assert set(item) == {"id", "labels", "descriptions"}
    assert set(item["labels"]) == {"en"} == set(item["descriptions"])
    gone = web.get(url, params={**ask, "ids": "Q851|Q9000000009", "props": "info"}).json()
    assert (gone["error"]["code"], gone["error"]["id"]) == ("no-such-entity", "Q9000000009")
