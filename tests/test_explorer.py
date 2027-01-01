"""The explorer's own modules, run under Node by `explorer_probe.mjs`.

What the page draws is seen only in a browser.
"""

import json
import subprocess
from pathlib import Path

import pytest
from helpers import read_jsonl, release
from typer.testing import CliRunner

from trivium.cli import app
from trivium.things.text import SAME_LETTER, TATWEEL, folded

PROBE = Path(__file__).with_name("explorer_probe.mjs")
FIND = {"ar": ["ابو نورة", "هلال", "عرب"], "en": ["sa", "ar"]}


def probe(op: str, given: object) -> dict:
    """The probe's answer as `out`, and as `strayed` what the page read that the contract does not name."""
    command = ["node", str(PROBE), op]
    done = subprocess.run(
        command, input=json.dumps(given), capture_output=True, encoding="utf-8", check=False
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.fixture(scope="module")
def releases(tmp_path_factory) -> dict[str, Path]:
    """The release each fixture profile builds, by its language."""
    built = {}
    for language in ("ar", "en"):
        root = tmp_path_factory.mktemp(language)
        places = ["--state", str(root / "state"), "--out", str(root / "out")]
        source = ["--profile", f"fixtures/profile-{language}.yaml", "--fixtures", "fixtures"]
        result = CliRunner().invoke(app, ["run", *source, *places, "--now", "2026-12-24"])
        assert result.exit_code == 0, result.output
        built[language] = root / "out" / "release-0001"
    return built


@pytest.fixture(scope="module")
def seen(releases) -> dict[str, dict]:
    """What the page makes of each of them."""
    return {
        language: probe("open", {"folder": str(folder), "find": FIND[language]})
        for language, folder in releases.items()
    }


def test_the_page_folds_a_text_as_the_engine_does(releases):
    texts = [
        "Saint-Étienne F.C.",
        "STRASSE Straße ΟΔΟΣ οδός",
        "İstanbul Diyarbakır",
        "ﬁancée №5 x² ½",
        "مُحَمَّد عبدة",
        f"الـ{TATWEEL}ـقاهرة",
        "٣ أفلام ۴",
        "a\u200db c\u0301d",
        "東京タワー 🗼 Ｔｏｋｙｏ",
        " ",
        # Each letter the engine folds, so one added there fails here until the page follows.
        *(f"ب{chr(letter)}ب" for letter in SAME_LETTER),
    ]
    for folder in releases.values():
        for thing in read_jsonl(folder / "things.jsonl.gz"):
            for name in thing["names"].values():
                texts += [name["name"], *name["accept"]]
    ours = probe("fold", texts)["out"]
    assert dict(zip(texts, ours, strict=True)) == {text: folded(text) for text in texts}


def test_the_page_reads_nothing_a_release_does_not_hold(releases, seen):
    folder = releases["ar"]
    held = {file.relative_to(folder).as_posix() for file in folder.rglob("*") if file.is_file()}
    assert set(seen["ar"]["out"]["asked"]) <= held
    assert seen["ar"]["strayed"] == []


def test_the_page_names_and_places_the_things_as_the_file_orders_them(releases, seen):
    rows = read_jsonl(releases["ar"] / "things.jsonl.gz")
    assert seen["ar"]["out"]["things"] == [
        [row["id"], row["names"]["ar"]["name"], place] for place, row in enumerate(rows, 1)
    ]


def test_a_thing_is_found_by_a_spelling_however_it_is_typed(seen):
    # "أبو نوره" is a spelling of محمد عبده.
    assert seen["ar"]["out"]["found"]["ابو نورة"] == ["wd:Q76796"]


def test_the_nearest_name_comes_before_the_better_known(seen):
    found = seen["en"]["out"]["found"]
    # A spelling of Saudi Arabia, the start of a word in one of Ronaldo's, the inside of one in Messi's.
    assert found["sa"] == ["wd:Q851", "wd:Q11571", "wd:Q615"]
    # A word of Saudi Arabia's name, then one of a spelling of Egypt, which is the better known.
    assert found["ar"][:2] == ["wd:Q851", "wd:Q79"]


def test_a_word_is_found_behind_an_article_written_onto_it(seen):
    found = seen["ar"]["out"]["found"]
    assert found["هلال"] == ["wd:Q73965"]
    # "العرب" ends with what was typed. The two better known hold it inside a word.
    assert found["عرب"] == ["wd:Q76796", "wd:Q851", "wd:Q79"]


def test_the_game_draws_two_things_of_the_pool(releases, seen):
    pool = {row["item"] for row in read_jsonl(releases["ar"] / "pools" / "names.jsonl.gz")}
    assert all(one != other and {one, other} <= pool for one, other in seen["ar"]["out"]["pairs"])


def test_every_language_of_the_page_has_every_word():
    words = probe("words", None)["out"]
    assert words == dict.fromkeys(words, words["en"])


def test_the_changes_name_what_came_and_count_what_moved(tmp_path):
    cairo = {
        "id": "wd:Q85",
        "kind": "city",
        "category": "geography",
        "regions": ["EG"],
        "fame": 0.25,
        "fame_parts": {"views": 18000.0, "affinity": 3.0, "home": True, "raw": 5.5},
        "names": {"ar": {"name": "القاهرة", "accept": []}},
    }

    def moved_on(things, pool):
        things[1]["fame"] = 0.7
        things[3], pool[3] = cairo, ("wd:Q85", 0.25)

    release(tmp_path)
    second = release(tmp_path, moved_on)
    assert probe("open", {"folder": str(second)})["out"]["changes"] == {
        "first": False,
        "previous": 1,
        "added": [["wd:Q85", "القاهرة", 4]],
        "removed": ["wd:Q3247658"],
        "changed": 1,
    }


def test_a_first_release_shows_nothing_as_added(seen):
    changes = seen["ar"]["out"]["changes"]
    assert changes["first"] and changes["added"] == []
