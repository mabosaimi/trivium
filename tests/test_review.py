from helpers import NOW, good, release
from typer.testing import CliRunner

from trivium import cli
from trivium.outputs import output_forms
from trivium.outputs.review import write_review
from trivium.things import build


def sheet(tmp_path, spoil=None, dropped=None) -> str:
    state, profile = good(tmp_path / "state", spoil)
    if dropped is not None:
        rows = [
            {
                "wiki": "ar.wikipedia",
                "page_id": n,
                "title": title,
                "qid": f"Q{n}",
                "views": views,
                "reason": reason,
                "detail": detail,
            }
            for n, (title, views, reason, detail) in enumerate(dropped, start=1)
        ]
        state.write("dropped", rows, build.DROPPED)
    return write_review(state, profile, tmp_path / "out", NOW).read_text(encoding="utf-8")


def section(text: str, heading: str) -> list[str]:
    """The lines under a `## ` heading, up to the next one."""
    lines = text.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0].splitlines()
    return [line for line in lines if line]


def test_the_sheet_has_its_sections(tmp_path):
    path = write_review(*good(tmp_path / "state"), tmp_path / "out", NOW)
    assert path.name == "review-0000.md"
    assert [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("## ")] == [
        "## Summary",
        "## Top 100",
        "## By category",
        "## Most read on phones",
        "## Dropped",
        "## Kinds to map next",
        "## Pools",
    ]


def test_the_sheet_is_numbered_after_the_last_release(tmp_path):
    release(tmp_path)
    assert write_review(*good(tmp_path / "state"), tmp_path / "out", NOW).name == "review-0001.md"


def test_the_summary_counts_pages_and_their_share_of_the_views(tmp_path):
    assert section(sheet(tmp_path), "Summary") == [
        "|  | pages | views | share |",
        "|---|---|---|---|",
        "| candidates | 6 | 594,690 | 100.0% |",
        "| kept | 4 | 105,474 | 17.7% |",
        "| excluded:adult-words | 1 | 362,637 | 61.0% |",
        "| unmapped-kind | 1 | 126,579 | 21.3% |",
    ]


def test_the_kept_things_most_read_on_phones_come_first(tmp_path):
    assert section(sheet(tmp_path), "Most read on phones")[-4:] == [
        "| هيفاء وهبي | music | 97% | 21,511 |",
        "| جدة | geography | 90% | 24,924 |",
        "| فيروز | music | 90% | 19,361 |",
        "| مصر | geography | 85% | 39,678 |",
    ]


def test_dropped_rows_show_their_reason(tmp_path):
    text = sheet(tmp_path)
    assert "| منصة مدرستي | unmapped-kind | platform as a service | 126,579 |" in section(text, "Dropped")
    assert section(text, "Kinds to map next")[2:] == ["| platform as a service | 1 | 126,579 | منصة مدرستي |"]


def test_kinds_to_map_are_grouped_with_their_two_most_read_examples(tmp_path):
    dropped = [
        ("لغة", 10.0, "unmapped-kind", "language"),
        ("العربية", 50.0, "unmapped-kind", "language"),
        ("الإنجليزية", 30.0, "unmapped-kind", "language"),
        ("الذكاء الاصطناعي", 80.0, "unmapped-kind", ""),
        ("كلب (جنس)", 999.0, "excluded:adult-words", ""),
    ]
    assert section(sheet(tmp_path, dropped=dropped), "Kinds to map next")[2:] == [
        "| language | 3 | 90 | العربية, الإنجليزية |",
        "| (no class) | 1 | 80 | الذكاء الاصطناعي |",
    ]


def test_the_same_state_gives_the_same_sheet(tmp_path):
    assert sheet(tmp_path / "a") == sheet(tmp_path / "b")


def test_a_pipe_in_a_name_does_not_break_the_table(tmp_path):
    text = sheet(tmp_path, lambda things, pool: things[0]["names"]["ar"].update(name="A|B"))
    assert "| 1 | A\\|B | country | geography | EG | 39,678 | +3.00 | yes |" in section(text, "Top 100")


def test_samples_come_from_the_best_and_the_least_known_fifths(tmp_path):
    def two_hundred_cities(things, pool):
        del things[:]
        for place in range(200):
            name = {"ar": {"name": f"T{place:03d}", "accept": []}}
            things.append({**CAIRO, "id": f"wd:Q{1000 + place}", "fame": (200 - place) / 200, "names": name})

    text = sheet(tmp_path, two_hundred_cities)
    assert len(section(text, "Top 100")) == 102 and "| 1 | T000 |" in section(text, "Top 100")[2]
    best, least = "\n".join(section(text, "By category")).split("Least known")
    shown = [
        [int(line.split("|")[1].strip()[1:]) for line in part.splitlines() if line.startswith("| T")]
        for part in (best, least)
    ]
    assert [len(part) for part in shown] == [30, 30]
    assert max(shown[0]) < 40 and min(shown[1]) >= 160
    # A sample of the fifth, not just its head.
    assert shown[0] != list(range(30))


def test_a_pool_shows_its_size_and_its_count_by_category(tmp_path):
    lines = section(sheet(tmp_path), "Pools")
    assert lines[:2] == ["### names", "4 items of 4. By category: geography 2, music 2."]
    assert "| مصر | geography | 1.000 |" in lines


def test_both_forms_are_registered():
    assert set(output_forms()) >= {"release", "review"}


def test_the_sample_command_writes_the_sheet_and_says_where(tmp_path):
    state, _ = good(tmp_path)
    args = [
        "--profile",
        "profiles/reference-ar.yaml",
        "--state",
        str(state.root),
        "--out",
        str(tmp_path / "out"),
    ]
    result = CliRunner().invoke(cli.app, ["sample", *args])
    assert result.exit_code == 0 and result.output.splitlines() == [str(tmp_path / "out" / "review-0000.md")]
    assert (tmp_path / "out" / "review-0000.md").exists()


CAIRO = {
    "id": "wd:Q85",
    "kind": "city",
    "category": "geography",
    "regions": ["EG"],
    "fame": 0.25,
    "fame_parts": {"views": 18000.0, "affinity": 3.0, "home": True, "raw": 5.5},
    "names": {"ar": {"name": "القاهرة", "accept": []}},
}
