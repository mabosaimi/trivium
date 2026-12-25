import re
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from trivium.cli import app
from trivium.state import State
from trivium.tables import RECORDS, TABLES, _table

PROFILE = ["--profile", "fixtures/profile-ar.yaml"]
SOURCE = ["--fixtures", "fixtures", "--now", "2026-12-24"]


def invoke(command: str, root: Path, *more: str):
    return CliRunner().invoke(app, [command, *PROFILE, "--state", str(root / "state"), *more])


def run(root: Path):
    return invoke("run", root, *SOURCE, "--out", str(root / "out"))


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    """A folder holding the state and the release of one run."""
    root = tmp_path_factory.mktemp("built")
    assert run(root).exit_code == 0
    return root


def aged(built: Path, root: Path, table: str) -> str:
    """Copies the run and rewrites one table of that name as a version without its last column left it."""
    shutil.copytree(built, root)
    state = State(root / "state")
    # The last of them: a month that is old among months that are not has to be found too.
    file = max(state.root.glob(re.sub("<[a-z]+>", "*", table) + ".parquet"))
    name = file.relative_to(state.root).with_suffix("").as_posix()
    column = list(TABLES[table])[-1]
    state.write(name, f'select * exclude ("{column}") from {state.table(name)}')
    return column


def things(root: Path) -> list[tuple]:
    state = State(root / "state")
    return state.con.execute(f"select * from {state.table('things')} order by id").fetchall()


def test_every_table_a_run_writes_is_listed_with_its_columns(built):
    state = built / "state"
    names = (file.relative_to(state).with_suffix("").as_posix() for file in state.rglob("*.parquet"))
    assert {_table(name) for name in names} == set(TABLES)


@pytest.mark.parametrize("table", [table for table in TABLES if table not in RECORDS])
def test_an_old_table_is_named_with_what_to_delete_and_the_next_run_builds_it_again(table, built, tmp_path):
    root = tmp_path / "copy"
    column = aged(built, root, table)
    refused = run(root)
    lines = refused.output.splitlines()
    assert refused.exit_code == 1 and len(lines) == 1, refused.output
    assert lines[0].startswith("fame failed: ") and f"{table} lacks {column}" in lines[0]
    for named in re.findall("`([^`]+)`", lines[0]):
        target = root / "state" / named
        shutil.rmtree(target) if named.endswith("/") else target.unlink()
    again = run(root)
    assert again.exit_code == 0, again.output
    assert things(root) == things(built)


@pytest.mark.parametrize("table", RECORDS)
def test_an_old_release_count_is_named_and_not_to_be_deleted(table, built, tmp_path):
    column = aged(built, tmp_path / "copy", table)
    refused = run(tmp_path / "copy")
    assert refused.exit_code == 1 and f"{table} lacks {column}" in refused.output
    assert "Delete" not in refused.output and len(refused.output.splitlines()) == 1


@pytest.mark.parametrize("command", ["things", "pools", "check", "release", "sample"])
def test_every_command_refuses_an_old_state(command, built, tmp_path):
    aged(built, tmp_path / "copy", "entities")
    out = ["--out", str(tmp_path / "out")]
    more = {"things": SOURCE, "release": out, "sample": out}.get(command, [])
    refused = invoke(command, tmp_path / "copy", *more)
    assert refused.exit_code == 1 and refused.output.startswith(f"{command} failed: an older version")
