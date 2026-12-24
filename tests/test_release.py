import hashlib
import json
import re

import pytest
import yaml
from helpers import NOW, good, read_jsonl, release
from typer.testing import CliRunner

from trivium import cli
from trivium.contract import Manifest, PoolItem, Thing
from trivium.outputs import output_forms
from trivium.outputs.release import ChecksFailed, write_release
from trivium.pools import POOL
from trivium.profile import Audience

CAIRO = {
    "id": "wd:Q85",
    "kind": "city",
    "category": "geography",
    "regions": ["EG"],
    "fame": 0.25,
    "fame_parts": {"views": 18000.0, "affinity": 3.0, "home": True, "raw": 5.5},
    "names": {"ar": {"name": "القاهرة", "accept": []}},
}


def files(folder):
    return sorted(str(f.relative_to(folder)) for f in folder.rglob("*") if f.is_file())


def text(path):
    return path.read_text(encoding="utf-8")


def test_the_folder_holds_exactly_these_files(tmp_path):
    folder = release(tmp_path)
    assert folder.name == "release-0001"
    assert files(folder) == [
        "changes.json",
        "credits.json",
        "manifest.json",
        "pools/names.jsonl.gz",
        "pools/names.parquet",
        "things.jsonl.gz",
        "things.parquet",
    ]


def test_the_manifest(tmp_path):
    m = json.loads(text(release(tmp_path) / "manifest.json"))
    assert (m["format"], m["release"], m["stage"], m["engine"], m["built_at"]) == (
        1,
        1,
        "early",
        "0.1.0",
        "2026-12-24T00:00:00Z",
    )
    assert m["profile"] == "reference-ar" and m["languages"] == ["ar"]
    assert m["layers"] == ["things"] and m["counts"] == {"things": 4}
    assert m["fame_months"] == ["2026-09", "2026-10", "2026-11"]
    assert m["pools"] == {"names": {"layer": "things", "purpose": "known", "items": 4}}
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", m["content_hash"])


def test_every_file_fits_the_contract(tmp_path):
    folder = release(tmp_path)
    Manifest.model_validate_json(text(folder / "manifest.json"))
    things = [Thing.model_validate(t) for t in read_jsonl(folder / "things.jsonl.gz")]
    assert things[0].fame == 1.0 and len(things) == 4
    assert all(PoolItem.model_validate(i) for i in read_jsonl(folder / "pools" / "names.jsonl.gz"))


def test_a_thing_line_has_its_keys_in_order(tmp_path):
    first = read_jsonl(release(tmp_path) / "things.jsonl.gz")[0]
    assert list(first) == ["id", "kind", "category", "regions", "fame", "fame_parts", "names"]
    assert list(first["fame_parts"]) == ["views", "affinity", "home", "raw"]
    assert first["names"] == {"ar": {"name": "مصر", "accept": ["جمهوريّة مصر العربيّة"]}}


def test_a_missing_language_is_left_out_of_names(tmp_path):
    def one_in_english(things, pool):
        things[1]["names"]["en"] = {"name": "Jeddah", "accept": []}

    state, profile = good(tmp_path, one_in_english)
    both = Audience(languages=["ar", "en"], wikis=["ar.wikipedia"])
    folder = write_release(state, profile.model_copy(update={"audience": both}), tmp_path / "out", NOW)
    egypt, jeddah = read_jsonl(folder / "things.jsonl.gz")[:2]
    assert list(egypt["names"]) == ["ar"] and list(jeddah["names"]) == ["ar", "en"]


def test_the_parquet_files_hold_the_same_rows(tmp_path):
    state, profile = good(tmp_path)
    folder = write_release(state, profile, tmp_path / "out", NOW)
    things = state.con.execute(f"select id, fame from read_parquet('{folder}/things.parquet')").fetchall()
    assert things == [(t["id"], t["fame"]) for t in read_jsonl(folder / "things.jsonl.gz")]
    assert things == [("wd:Q79", 1.0), ("wd:Q374365", 0.75), ("wd:Q651785", 0.5), ("wd:Q3247658", 0.25)]
    pool = state.con.execute(
        f"select item, weight from read_parquet('{folder}/pools/names.parquet')"
    ).fetchall()
    assert (
        pool == [(i["item"], i["weight"]) for i in read_jsonl(folder / "pools" / "names.jsonl.gz")] == things
    )


def test_the_same_state_gives_the_same_bytes(tmp_path):
    a, b = release(tmp_path / "a"), release(tmp_path / "b")
    for name in ["things.jsonl.gz", "pools/names.jsonl.gz", "credits.json", "changes.json", "manifest.json"]:
        assert (a / name).read_bytes() == (b / name).read_bytes()
    # Two builds a second apart must match too: the gzip header holds no time and no file name.
    header = (a / "things.jsonl.gz").read_bytes()[:10]
    assert header[4:8] == b"\0\0\0\0" and not header[3] & 8


def test_the_content_hash_is_of_the_things_then_each_pool_under_its_name(tmp_path):
    def with_a_second_pool(things, pool):
        things.append(CAIRO)

    state, profile = good(tmp_path, with_a_second_pool)
    state.write("pools/a-first", [{"item": "wd:Q85", "weight": 0.25}], POOL)
    pools = {**profile.pools, "a-first": profile.pools["names"].model_copy(update={"min_per_category": 0})}
    folder = write_release(state, profile.model_copy(update={"pools": pools}), tmp_path / "out", NOW)
    lines = b"".join(
        [
            json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
            for row in read_jsonl(folder / "things.jsonl.gz")
        ]
        + [b"pool a-first\n", b'{"item":"wd:Q85","weight":0.25}\n', b"pool names\n"]
        + [
            json.dumps(row, separators=(",", ":")).encode() + b"\n"
            for row in read_jsonl(folder / "pools" / "names.jsonl.gz")
        ]
    )
    assert (
        json.loads(text(folder / "manifest.json"))["content_hash"]
        == "sha256:" + hashlib.sha256(lines).hexdigest()
    )


def test_an_unchanged_state_makes_no_new_release(tmp_path):
    s, p = good(tmp_path / "state")
    assert write_release(s, p, tmp_path / "out", NOW).name == "release-0001"
    assert write_release(s, p, tmp_path / "out", NOW) is None
    assert [f.name for f in (tmp_path / "out").iterdir()] == ["release-0001"]


def test_a_second_release_counts_up_and_lists_what_changed(tmp_path):
    first = release(tmp_path)
    assert json.loads(text(first / "changes.json")) == {
        "previous": 0,
        "added": ["wd:Q3247658", "wd:Q374365", "wd:Q651785", "wd:Q79"],
        "changed": [],
        "removed": [],
    }

    def moved_on(things, pool):
        things[1]["fame"] = 0.7
        things[3], pool[3] = CAIRO, ("wd:Q85", 0.25)

    second = release(tmp_path, moved_on)
    assert second.name == "release-0002"
    assert json.loads(text(second / "changes.json")) == {
        "previous": 1,
        "added": ["wd:Q85"],
        "changed": ["wd:Q374365"],
        "removed": ["wd:Q3247658"],
    }
    assert json.loads(text(second / "manifest.json"))["release"] == 2
    # The newest release is the one to compare with, and the older ones stay on record.
    assert release(tmp_path, moved_on) is None
    state, _ = good(tmp_path / "state", moved_on)
    assert state.con.execute(
        f"select number, things from {state.table('releases')} order by 1"
    ).fetchall() == [
        (1, 4),
        (2, 4),
    ]


def test_a_renamed_pool_is_a_new_release(tmp_path):
    state, profile = good(tmp_path)
    write_release(state, profile, tmp_path / "out", NOW)
    state.path("pools/names").rename(state.path("pools/known"))
    renamed = profile.model_copy(update={"pools": {"known": profile.pools["names"]}})
    folder = write_release(state, renamed, tmp_path / "out", NOW)
    assert folder.name == "release-0002" and "pools/known.parquet" in files(folder)


def test_a_pool_the_profile_dropped_is_not_released(tmp_path):
    state, profile = good(tmp_path)
    state.write("pools/old", [{"item": "wd:Q79", "weight": 1.0}], POOL)
    assert [f for f in files(write_release(state, profile, tmp_path / "out", NOW)) if "old" in f] == []


def test_a_failing_check_blocks_the_release(tmp_path):
    with pytest.raises(ChecksFailed) as e:
        release(tmp_path, spoil=lambda things, pool: things[0].update(fame=1.2))
    assert [f.name for f in e.value.failures] == ["fame_range"] and not (tmp_path / "out").exists()


def test_a_release_is_never_overwritten(tmp_path):
    state, profile = good(tmp_path)
    taken = tmp_path / "out" / "release-0001" / "manifest.json"
    taken.parent.mkdir(parents=True)
    taken.write_text("kept", encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_release(state, profile, tmp_path / "out", NOW)
    assert files(tmp_path / "out") == ["release-0001/manifest.json"] and text(taken) == "kept"
    assert not state.exists("releases")


def test_what_a_run_that_died_left_behind_is_cleared(tmp_path):
    state, profile = good(tmp_path)
    stale = tmp_path / "out" / "release-0001.partial" / "half-written"
    stale.parent.mkdir(parents=True)
    stale.write_text("half", encoding="utf-8")
    folder = write_release(state, profile, tmp_path / "out", NOW)
    assert [f.name for f in (tmp_path / "out").iterdir()] == ["release-0001"]
    assert len(files(folder)) == 7


def test_the_release_form_is_registered():
    assert output_forms()["release"] is write_release


def run_release(tmp_path, spoil=None):
    state, profile = good(tmp_path, spoil)
    path = tmp_path / "profile.yaml"
    settings = profile.model_dump(mode="json", exclude_none=True)
    path.write_text(yaml.safe_dump(settings, allow_unicode=True, sort_keys=False), encoding="utf-8")
    args = ["--profile", str(path), "--state", str(state.root), "--out", str(tmp_path / "out")]
    return CliRunner().invoke(cli.app, ["release", *args, "--now", "2026-12-24"])


def test_the_command_says_what_it_released_and_then_that_nothing_changed(tmp_path):
    result = run_release(tmp_path)
    assert result.exit_code == 0
    assert result.output.splitlines() == [
        f"release 1: 4 things, pools names 4, in {tmp_path / 'out' / 'release-0001'}"
    ]
    again = run_release(tmp_path)
    assert again.exit_code == 0 and again.output.splitlines() == ["nothing changed since release 1"]


def test_the_command_shows_the_checks_that_blocked_it(tmp_path):
    result = run_release(tmp_path, lambda things, pool: things[0].update(fame=1.2))
    assert result.exit_code == 1 and not (tmp_path / "out").exists()
    assert result.output.splitlines() == [
        "fame_range:",
        "  ('wd:Q79', 1.2)",
        "release failed: 1 check failed",
    ]


def test_the_schema_command_writes_the_four_schemas(tmp_path):
    result = CliRunner().invoke(cli.app, ["schema", "--out", str(tmp_path)])
    assert result.exit_code == 0 and len(list(tmp_path.glob("*.schema.json"))) == 4
