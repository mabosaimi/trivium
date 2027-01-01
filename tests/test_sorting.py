"""`tools/sorting.py`, run as someone judging a change to a rule runs it."""

import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from trivium.cli import app

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "sorting.py"
PROFILE = ROOT / "fixtures" / "profile-ar.yaml"


@pytest.fixture(scope="module")
def state(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("built")
    source = ["--profile", str(PROFILE), "--fixtures", "fixtures", "--now", "2026-12-24"]
    places = ["--state", str(root / "state"), "--out", str(root / "out")]
    assert CliRunner().invoke(app, ["run", *source, *places]).exit_code == 0
    return root / "state"


def sorting(state: Path, *more: str, profile: Path = PROFILE) -> list[str]:
    command = [sys.executable, str(TOOL), "--profile", str(profile), "--state", str(state), *more]
    done = subprocess.run(command, check=False, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return done.stdout.splitlines()


def test_each_candidate_item_is_listed_once_with_how_it_was_sorted(state):
    lines = [line.split("\t") for line in sorting(state)]
    by_item = {qid: (views, name, verdict) for qid, views, name, verdict in lines}
    # The 12 the release kept and the 10 items it dropped. The two pages with no item are not sorted by any rule.
    assert len(by_item) == len(lines) == 22
    assert [qid for qid, *_ in lines[:3]] == ["Q5296", "Q149892", "Q9000000005"]
    assert by_item["Q851"] == ("41000", "السعودية", "country (geography)")
    assert by_item["Q149892"][2] == "excluded:adult-words"
    assert by_item["Q25752879"][2] == "category-not-listed [politics]"
    # Nothing is cut unless asked, so a change of kind is not hidden by who fell below the cut.
    assert by_item["Q84"][2] == "city (geography)"
    cut = dict(line.split("\t")[::3] for line in sorting(state, "--keep", "12"))
    assert cut["Q84"] == "below-cut" and cut["Q851"] == "country (geography)"


def test_an_item_dropped_under_two_wikis_is_listed_once(tmp_path):
    settings = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
    settings["audience"] |= {"languages": ["ar", "en"], "wikis": ["ar.wikipedia", "en.wikipedia"]}
    both = tmp_path / "profile.yaml"
    both.write_text(yaml.safe_dump(settings, allow_unicode=True), encoding="utf-8")
    source = ["--profile", str(both), "--fixtures", "fixtures", "--now", "2026-12-24"]
    places = ["--state", str(tmp_path / "state"), "--out", str(tmp_path / "out")]
    assert CliRunner().invoke(app, ["run", *source, *places]).exit_code == 0
    lines = [line.split("\t") for line in sorting(tmp_path / "state", "--keep", "3", profile=both)]
    # London: 9,200 views in Arabic and 92,000 in English. Its name is the title of the page read most.
    assert [line for line in lines if line[0] == "Q84"] == [["Q84", "101200", "London", "below-cut"]]


def test_a_changed_profile_shows_what_moved_and_the_state_is_left_as_it_was(state, tmp_path):
    held = {file: file.read_bytes() for file in state.rglob("*") if file.is_file()}
    before = tmp_path / "before.tsv"
    before.write_text("\n".join(sorting(state)) + "\n", encoding="utf-8")
    settings = yaml.safe_load(PROFILE.read_text(encoding="utf-8"))
    changed = tmp_path / "profile.yaml"
    settings |= {"mapping": {"musician": "film-tv"}, "categories": [*settings["categories"], "politics"]}
    changed.write_text(yaml.safe_dump(settings, allow_unicode=True), encoding="utf-8")
    assert sorting(state, "--since", str(before), profile=changed) == [
        "       8,600  تايلور سويفت: musician (music) -> musician (film-tv)",
        "       8,100  محمد عبده: musician (music) -> musician (film-tv)",
        "         400  عبد الرحمن السيد: category-not-listed [politics] -> politician (politics)",
        "3 moved",
        "     2  musician (music) -> musician (film-tv)",
        # A move is counted without the detail of why a thing was dropped, or each would be a move of its own.
        "     1  category-not-listed -> politician (politics)",
    ]
    assert sorting(state, "--since", str(before)) == ["0 moved"]
    assert {file: file.read_bytes() for file in state.rglob("*") if file.is_file()} == held
