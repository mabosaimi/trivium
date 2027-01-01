import re
from pathlib import Path

import pytest
import typer
import yaml
from typer.testing import CliRunner

from trivium.cli import app
from trivium.contract import Thing
from trivium.outputs.release import CREDITS
from trivium.profile import Condition, load_profile

ROOT = Path(__file__).resolve().parent.parent
ARCHITECTURE = ROOT / "docs" / "architecture.md"
CARD = ROOT / "docs" / "dataset-card.md"
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
FENCED = re.compile(r"^```.*?^```", re.MULTILINE | re.DOTALL)
SECTION = re.compile(r"^## (.+?)\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)
SOURCE = ["--fixtures", "fixtures", "--now", "2026-12-24"]


def links(page: Path) -> set[Path]:
    """The files of this repo that a page links to."""
    targets = LINK.findall(FENCED.sub("", page.read_text(encoding="utf-8")))
    local = (target.partition("#")[0] for target in targets if "://" not in target)
    return {(page.parent / target).resolve() for target in local if target}


def sections(page: Path) -> dict[str, str]:
    return dict(SECTION.findall(page.read_text(encoding="utf-8")))


def rows(section: str, page: Path = ARCHITECTURE) -> list[tuple[str, ...]]:
    """The rows of a section's table: what each row names in backticks."""
    lines = sections(page)[section].splitlines()
    return [tuple(re.findall(r"`([^`]+)`", line)) for line in lines if line.startswith("| `")]


def cells(section: str, page: Path) -> list[list[str]]:
    """The rows of a section's table under its two heading lines, cell by cell."""
    lines = [line for line in sections(page)[section].splitlines() if line.startswith("|")]
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in lines[2:]]


def invoke(command: str, state: Path, *more: str) -> None:
    places = ["--profile", "fixtures/profile-ar.yaml", "--state", str(state), *more]
    result = CliRunner().invoke(app, [command, *places])
    assert result.exit_code == 0, result.output


def tables(state: Path) -> set[str]:
    """The tables a state holds. One per wiki and month, or per pool, goes under a single name."""
    names = (file.relative_to(state).with_suffix("").as_posix() for file in state.rglob("*.parquet"))
    return {
        re.sub(r"^pools/.+", "pools/<name>", re.sub(r"^pageviews/.+", "pageviews/<wiki>/<month>", name))
        for name in names
    }


def test_every_link_in_the_docs_leads_to_a_file():
    pages = [*ROOT.glob("*.md"), *ROOT.glob("docs/**/*.md"), *ROOT.glob("examples/**/*.md")]
    dead = {(page.name, str(target)) for page in pages for target in links(page) if not target.exists()}
    assert not dead


def test_every_module_is_on_the_architecture_page():
    modules = {file for file in (ROOT / "src").rglob("*.py") if file.stat().st_size}
    assert not {file.relative_to(ROOT).as_posix() for file in modules - links(ARCHITECTURE)}


def test_the_architecture_page_lists_the_commands_there_are():
    assert sorted(row[0] for row in rows("Commands")) == sorted(typer.main.get_command(app).commands)


def test_the_architecture_page_puts_each_table_under_the_command_that_writes_it(tmp_path):
    steps = {"fame": SOURCE, "things": SOURCE, "pools": [], "release": ["--out", str(tmp_path / "out")]}
    written: dict[str, str] = {}
    for command, more in steps.items():
        invoke(command, tmp_path / "steps", *more)
        for table in sorted(tables(tmp_path / "steps")):
            written.setdefault(table, command)
    # A step that joins `run` and writes a table has to join the steps above, and so the page.
    invoke("run", tmp_path / "whole", *SOURCE, "--out", str(tmp_path / "whole-out"))
    assert tables(tmp_path / "whole") == set(written)
    assert {row[0]: row[1] for row in rows("State")} == written


@pytest.fixture(scope="module")
def released(tmp_path_factory) -> list[str]:
    """The files of a release, a pool's two under one name each."""
    root = tmp_path_factory.mktemp("released")
    invoke("run", root / "state", *SOURCE, "--out", str(root))
    folder = root / "release-0001"
    files = (file.relative_to(folder).as_posix() for file in folder.rglob("*") if file.is_file())
    return sorted(re.sub(r"^pools/[^.]+", "pools/<name>", file) for file in files)


def test_the_readme_lists_the_files_of_a_release(released):
    listed = re.findall(r"^  (\S+)", sections(ROOT / "README.md")["What a release holds"], re.MULTILINE)
    assert sorted(listed) == released


def test_the_dataset_card_describes_a_release(released):
    assert sorted(row[0] for row in rows("Files", CARD)) == released
    assert [row[0] for row in rows("A thing", CARD)] == list(Thing.model_fields)
    credited = [(credit["source"], credit["licence"]) for credit in CREDITS]
    assert [tuple(row[:2]) for row in cells("Sources", CARD)] == credited


def test_the_card_and_the_reference_run_name_the_profiles_there_are():
    profiles = sorted(file.stem for file in (ROOT / "profiles").glob("*.yaml"))
    front = yaml.safe_load(CARD.read_text(encoding="utf-8").split("---\n")[1])
    assert {config["config_name"]: config["data_files"] for config in front["configs"]} == {
        profile: f"{profile}/latest/things.parquet" for profile in profiles
    }
    assert [row[0] for row in rows("Profiles", CARD)] == [f"{profile}/latest/" for profile in profiles]
    run = yaml.safe_load((ROOT / ".github" / "workflows" / "reference.yml").read_text(encoding="utf-8"))
    assert run["jobs"]["profile"]["strategy"]["matrix"]["profile"] == profiles


def test_the_card_gives_the_sizes_and_categories_the_profiles_ask_for():
    said = sections(CARD)
    (listed,) = [line for line in said["A thing"].splitlines() if line.startswith("The categories are")]
    for file in sorted((ROOT / "profiles").glob("*.yaml")):
        profile = load_profile(file)
        assert f"the {profile.things.keep:,} best known" in said["Profiles"]
        assert f"{profile.things.candidates:,} most-read" in said["Profiles"]
        assert f"the {profile.pools['names'].size:,} best known" in said["Files"]
        assert re.findall(r"`([^`]+)`", listed) == profile.categories


def bars(cond: Condition) -> list[float]:
    """Every bar on the phone share that a rule sets."""
    found = [] if cond.min_mobile_share is None else [cond.min_mobile_share]
    return found + [bar for part in (cond.any or []) + (cond.all or []) for bar in bars(part)]


def test_the_docs_give_the_phone_bars_the_profiles_set():
    design = (ROOT / "docs" / "design.md").read_text(encoding="utf-8")
    # The paragraph gives other shares too, so only what follows this counts.
    named = design.partition("So a profile sets its own bar")[2].partition("\n")[0]
    left_out = sections(CARD)["What is left out"]
    for file in sorted((ROOT / "profiles").glob("*.yaml")):
        for bar in bars(load_profile(file).exclusions["search-bait"]):
            assert f"{bar:.0%}" in named, file.stem
            assert f"{bar:.0%}" in left_out, file.stem


def test_the_reference_run_gives_its_build_no_token():
    run = yaml.safe_load((ROOT / ".github" / "workflows" / "reference.yml").read_text(encoding="utf-8"))
    job = run["jobs"]["profile"]
    checkout = next(step for step in job["steps"] if step.get("uses", "").startswith("actions/checkout@"))
    assert checkout.get("with", {}).get("persist-credentials") is False
    build = next(step for step in job["steps"] if step.get("name") == "build")
    given = {**run.get("env", {}), **job.get("env", {}), **build.get("env", {})}
    assert not [
        value for value in given.values() if "token" in str(value).lower() or "secrets." in str(value)
    ]


def test_the_docs_say_when_the_reference_run_starts():
    run = yaml.safe_load((ROOT / ".github" / "workflows" / "reference.yml").read_text(encoding="utf-8"))
    # YAML reads the key `on` as true.
    (timed,) = run[True]["schedule"]
    *_, day, month, weekday = timed["cron"].split()
    assert (day, month) == ("*", "*")
    named = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"][int(weekday)]
    assert f"every {named}" in sections(ROOT / "README.md")["The reference run"]
    assert f"every {named}" in sections(CARD)["Profiles"]
    design = (ROOT / "docs" / "design.md").read_text(encoding="utf-8")
    assert f"every {named}" in next(line for line in design.splitlines() if line.startswith("**Status:**"))
