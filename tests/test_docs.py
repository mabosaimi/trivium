import re
from pathlib import Path

import typer
from typer.testing import CliRunner

from trivium.cli import app

ROOT = Path(__file__).resolve().parent.parent
ARCHITECTURE = ROOT / "docs" / "architecture.md"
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


def rows(section: str) -> list[tuple[str, ...]]:
    """The rows of a table on the architecture page: what each row names in backticks."""
    lines = sections(ARCHITECTURE)[section].splitlines()
    return [tuple(re.findall(r"`([^`]+)`", line)) for line in lines if line.startswith("| `")]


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


def test_the_readme_lists_the_files_of_a_release(tmp_path):
    invoke("run", tmp_path / "state", *SOURCE, "--out", str(tmp_path))
    folder = tmp_path / "release-0001"
    held = {
        re.sub(r"^pools/[^.]+", "pools/<name>", file.relative_to(folder).as_posix())
        for file in folder.rglob("*")
        if file.is_file()
    }
    listed = re.findall(r"^  (\S+)", sections(ROOT / "README.md")["What a release holds"], re.MULTILINE)
    assert sorted(listed) == sorted(held)
