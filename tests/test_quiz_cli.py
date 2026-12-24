import gzip
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from helpers import read_jsonl
from typer.testing import CliRunner

from trivium.cli import app
from trivium.contract import AnswerRecord

SCRIPT = Path("examples/quiz-cli/quiz_cli.py")


@pytest.fixture(scope="module")
def english_release(tmp_path_factory):
    root = tmp_path_factory.mktemp("english")
    places = ["--state", str(root / "state"), "--out", str(root / "out"), "--fixtures", "fixtures"]
    result = CliRunner().invoke(
        app, ["run", "--profile", "fixtures/profile-en.yaml", *places, "--now", "2026-12-24"]
    )
    assert result.exit_code == 0, result.output
    return root / "out" / "release-0001"


def play(release, answers, keys, rounds=3, seed=1):
    # -I and -S leave only the standard library on the path: the example must need nothing else.
    command = [sys.executable, "-I", "-S", str(SCRIPT), "--release", str(release), "--pool", "names"]
    command += ["--rounds", str(rounds), "--answers", str(answers), "--seed", str(seed)]
    return subprocess.run(command, input=keys, capture_output=True, text=True, check=False)


def records(path):
    return [AnswerRecord.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_a_session_writes_one_record_per_name(english_release, tmp_path):
    out = play(english_release, tmp_path / "a.jsonl", "g\np\ng\ng\ng\n")
    played = records(tmp_path / "a.jsonl")
    assert out.returncode == 0, out.stderr
    assert [r.correct for r in played] == [1, 0, 1]
    assert len({r.session for r in played}) == 1 and len({r.item for r in played}) == 3
    assert all(r.release == 1 and re.fullmatch(r"[0-9a-f]{8}", r.session) for r in played)
    assert all((r.asked, r.answered) == (1, 1) and r.ms >= 0 for r in played)


def test_the_names_shown_are_in_the_release(english_release, tmp_path):
    out = play(english_release, tmp_path / "a.jsonl", "g\ng\ng\n")
    names = {
        thing["id"]: thing["names"]["en"]["name"] for thing in read_jsonl(english_release / "things.jsonl.gz")
    }
    pool = {row["item"] for row in read_jsonl(english_release / "pools" / "names.jsonl.gz")}
    played = records(tmp_path / "a.jsonl")
    assert out.stdout.splitlines()[:3] == [names[r.item] for r in played]
    assert {r.item for r in played} <= pool


def test_a_second_session_adds_to_the_file_under_a_new_session(english_release, tmp_path):
    play(english_release, tmp_path / "a.jsonl", "g\n", rounds=1)
    play(english_release, tmp_path / "a.jsonl", "g\n", rounds=1)
    first, second = records(tmp_path / "a.jsonl")
    assert first.session != second.session
    assert first.item == second.item, "the same seed draws the same names"


def test_an_unknown_format_is_refused(english_release, tmp_path):
    newer = tmp_path / "release"
    shutil.copytree(english_release, newer)
    manifest = json.loads((newer / "manifest.json").read_text(encoding="utf-8"))
    (newer / "manifest.json").write_text(json.dumps({**manifest, "format": 2}), encoding="utf-8")
    out = play(newer, tmp_path / "a.jsonl", "g\n")
    assert out.returncode == 2 and "format 2" in out.stderr and not (tmp_path / "a.jsonl").exists()


def test_more_rounds_than_names_stops_at_the_pool(english_release, tmp_path):
    play(english_release, tmp_path / "a.jsonl", "g\n" * 99, rounds=99)
    assert len(records(tmp_path / "a.jsonl")) == 5


def test_the_input_ending_early_ends_the_session(english_release, tmp_path):
    out = play(english_release, tmp_path / "a.jsonl", "g\n")
    assert out.returncode == 0 and len(records(tmp_path / "a.jsonl")) == 1


def test_a_thing_with_no_name_in_the_language_is_skipped(english_release, tmp_path):
    bare = tmp_path / "release"
    shutil.copytree(english_release, bare)
    things = read_jsonl(bare / "things.jsonl.gz")
    nameless = read_jsonl(bare / "pools" / "names.jsonl.gz")[0]["item"]
    with gzip.open(bare / "things.jsonl.gz", "wt", encoding="utf-8") as out:
        for thing in things:
            names = {} if thing["id"] == nameless else thing["names"]
            out.write(json.dumps({**thing, "names": names}) + "\n")
    played = play(bare, tmp_path / "a.jsonl", "g\n" * 99, rounds=99)
    assert played.returncode == 0, played.stderr
    shown = {r.item for r in records(tmp_path / "a.jsonl")}
    assert len(shown) == 4 and nameless not in shown


def test_a_heavier_item_is_drawn_first_more_often():
    spec = importlib.util.spec_from_file_location("quiz_cli", SCRIPT)
    quiz = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(quiz)
    pool = [{"item": "light", "weight": 1}, {"item": "heavy", "weight": 9}, {"item": "never", "weight": 0}]
    draws = [quiz.draw(pool, 3, seed) for seed in range(200)]
    assert all(sorted(d) == ["heavy", "light"] for d in draws)
    assert 160 < sum(d[0] == "heavy" for d in draws) < 200
