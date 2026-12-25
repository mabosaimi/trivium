"""`tools/publish.py`, run as the reference run runs it.

`gh` and `hf` are stood in for by `fake_hub.py`. What the real ones do is seen only in a real run.
"""

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from trivium.cli import app

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "publish.py"
FAKE = Path(__file__).with_name("fake_hub.py")
RELEASE = ["ar-release-0001.tar.gz", "manifest.json"]


def build(work: Path, *more: str) -> None:
    places = ["--state", str(work / "state" / "ar"), "--out", str(work / "out" / "ar")]
    source = ["--profile", "fixtures/profile-ar.yaml", "--fixtures", "fixtures", "--now", "2026-12-24"]
    result = CliRunner().invoke(app, ["run", *source, *places, *more])
    assert result.exit_code == 0, result.output


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    work = tmp_path_factory.mktemp("built")
    build(work)
    return work


@pytest.fixture
def work(built, tmp_path) -> Path:
    """A workspace after one build: a state and `release-0001`."""
    return shutil.copytree(built, tmp_path / "work")


@pytest.fixture
def fresh(tmp_path) -> Path:
    """A workspace as a new run finds it."""
    folder = tmp_path / "fresh"
    folder.mkdir()
    return folder


@pytest.fixture
def hub(tmp_path) -> Path:
    """Where the fake hosts keep what they are sent, with `gh` and `hf` in its `bin`."""
    hub = tmp_path / "hub"
    (hub / "bin").mkdir(parents=True)
    for name in ("gh", "hf"):
        script = hub / "bin" / name
        script.write_text(f'#!/bin/sh\nexec "{sys.executable}" -S "{FAKE}" {name} "$@"\n')
        script.chmod(0o755)
    return hub


def tool(work: Path, hub: Path, command: str, **more: str) -> subprocess.CompletedProcess:
    env = {
        "PATH": f"{hub / 'bin'}{os.pathsep}{os.environ['PATH']}",
        "FAKE_HUB": str(hub),
        "HF_DATASET": "someone/things",
        "HF_TOKEN": "a-token",
        **more,
    }
    command = [sys.executable, str(TOOL), command, "ar"]
    return subprocess.run(command, cwd=work, env=env, capture_output=True, text=True, check=False)


def releases(hub: Path) -> dict[str, dict]:
    listing = hub / "releases.json"
    return {r["tag_name"]: r for r in json.loads(listing.read_text())} if listing.exists() else {}


def assets(hub: Path, tag: str) -> list[str]:
    return sorted(asset["name"] for asset in releases(hub)[tag]["assets"])


def files(folder: Path) -> dict[str, bytes]:
    return {
        file.relative_to(folder).as_posix(): file.read_bytes() for file in folder.rglob("*") if file.is_file()
    }


def seed(hub: Path, tag: str, held: dict[str, bytes], draft: bool = False, cut_short: str = "") -> None:
    """Puts a release on the fake GitHub. The asset named by `cut_short` never finished uploading."""
    for name, data in held.items():
        target = hub / "assets" / tag / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    listed = [{"name": name, "state": "open" if name == cut_short else "uploaded"} for name in held]
    known = list(releases(hub).values())
    (hub / "releases.json").write_text(
        json.dumps([*known, {"tag_name": tag, "draft": draft, "assets": listed}])
    )


def log(work: Path, result: subprocess.CompletedProcess) -> None:
    """What the workflow does with the lines of a publish that passed."""
    with (work / "releases.log").open("a") as lines:
        lines.write(result.stdout)


def kept(profile: str, mark: str) -> bytes:
    """A kept state whose only table holds `mark`."""
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as tar:
        entry = tarfile.TarInfo(f"state/{profile}/mark.parquet")
        entry.size = len(mark)
        tar.addfile(entry, io.BytesIO(mark.encode()))
    return packed.getvalue()


@pytest.mark.parametrize("command", ["restore", "publish"])
def test_a_state_release_someone_made_public_stops_the_run(command, work, fresh, hub):
    seed(hub, "state", {"state-ar-0001.tar.gz": kept("ar", "old")})
    result = tool(fresh if command == "restore" else work, hub, command)
    assert result.returncode == 1 and "no longer a draft" in result.stderr
    # Nothing came down from the open release, no state went up into it, and nothing was published.
    assert not (fresh / "state").exists()
    assert assets(hub, "state") == ["state-ar-0001.tar.gz"] and list(releases(hub)) == ["state"]


def test_a_release_is_published_once(work, hub, tmp_path):
    folder = work / "out" / "ar" / "release-0001"
    made = json.loads((folder / "manifest.json").read_text())

    first = tool(work, hub, "publish")
    assert first.returncode == 0, first.stderr
    assert first.stdout == f"2026-12-24 ar 0001 {made['content_hash']} things=12\n"
    assert assets(hub, "ar-0001") == RELEASE
    with tarfile.open(hub / "assets" / "ar-0001" / "ar-release-0001.tar.gz") as packed:
        packed.extractall(tmp_path, filter="data")
    assert files(tmp_path / "release-0001") == files(folder)

    log(work, first)
    again = tool(work, hub, "publish")
    assert again.returncode == 0, again.stderr
    assert re.fullmatch(r"\d{4}-\d\d-\d\d ar unchanged \(0001\)\n", again.stdout)


def test_a_number_taken_by_other_content_stops_the_run(work, hub):
    seed(hub, "ar-0001", {"manifest.json": b'{"content_hash": "sha256:other"}'})
    result = tool(work, hub, "publish")
    assert result.returncode != 0 and "ar-0001" in result.stderr
    # Nothing is kept either: the next run starts from the last state that was good.
    assert list(releases(hub)) == ["ar-0001"]
    assert not (hub / "dataset").exists()


def test_a_release_waits_for_its_state_to_be_kept(work, hub):
    result = tool(work, hub, "publish", FAKE_FAILS="release upload state")
    assert result.returncode != 0
    assert "ar-0001" not in releases(hub)


def test_the_kept_state_is_a_draft(work, hub):
    assert tool(work, hub, "publish").returncode == 0
    assert releases(hub)["state"]["draft"] is True


def test_restore_brings_back_every_table_and_the_last_release(work, hub, fresh):
    assert tool(work, hub, "publish").returncode == 0
    # A run that changed nothing keeps a state too, and the release it stands on goes with it.
    assert tool(work, hub, "publish").returncode == 0
    result = tool(fresh, hub, "restore")
    assert result.returncode == 0, result.stderr
    assert files(fresh / "state") == files(work / "state")
    assert files(fresh / "out" / "ar" / "release-0001") == files(work / "out" / "ar" / "release-0001")


def test_the_next_run_finishes_a_publish_that_stopped_halfway(work, hub, fresh):
    assert tool(work, hub, "publish", FAKE_FAILS="release create ar-0001").returncode != 0

    assert tool(fresh, hub, "restore").returncode == 0
    build(fresh, "--keep", "11")
    # It stops at the same place again, now with two releases that GitHub lacks.
    assert tool(fresh, hub, "publish", FAKE_FAILS="release create ar-0001").returncode != 0
    shutil.rmtree(fresh)
    fresh.mkdir()

    assert tool(fresh, hub, "restore").returncode == 0
    result = tool(fresh, hub, "publish")
    assert result.returncode == 0, result.stderr
    assert [line.split()[2] for line in result.stdout.splitlines()] == ["0001", "0002"]
    assert assets(hub, "ar-0001") == RELEASE
    assert files(hub / "dataset" / "main" / "ar" / "latest") == files(fresh / "out" / "ar" / "release-0002")


def test_the_next_run_finishes_one_that_stopped_after_the_release(work, hub):
    made = json.loads((work / "out" / "ar" / "release-0001" / "manifest.json").read_text())
    stopped = tool(work, hub, "publish", FAKE_FAILS="upload someone/things")
    # The release is made, and the workflow logs nothing of a publish that failed.
    assert stopped.returncode != 0 and assets(hub, "ar-0001") == RELEASE

    result = tool(work, hub, "publish")
    assert result.returncode == 0, result.stderr
    lost, unchanged = result.stdout.splitlines()
    assert lost == f"2026-12-24 ar 0001 {made['content_hash']} things=12"
    assert unchanged.endswith("ar unchanged (0001)")
    assert files(hub / "dataset" / "main" / "ar" / "latest") == files(work / "out" / "ar" / "release-0001")


def test_an_archive_names_no_owner(work, hub):
    assert tool(work, hub, "publish").returncode == 0
    for tag, name in (("ar-0001", "ar-release-0001.tar.gz"), ("state", "state-ar-0001.tar.gz")):
        with tarfile.open(hub / "assets" / tag / name) as packed:
            assert {(m.uid, m.gid, m.uname, m.gname) for m in packed} == {(0, 0, "", "")}


def test_the_first_run_has_no_state_to_restore(hub, fresh):
    result = tool(fresh, hub, "restore")
    assert result.returncode == 0, result.stderr
    assert not (fresh / "state").exists()


def test_restore_takes_the_newest_state_that_arrived_whole(hub, fresh):
    held = {
        "state-ar-0001.tar.gz": kept("ar", "first"),
        "state-ar-0002.tar.gz": kept("ar", "second"),
        "state-ar-0003.tar.gz": b"cut short",
        "state-en-0009.tar.gz": kept("en", "another profile"),
    }
    seed(hub, "state", held, draft=True, cut_short="state-ar-0003.tar.gz")
    result = tool(fresh, hub, "restore")
    assert result.returncode == 0, result.stderr
    assert files(fresh) == {"state/ar/mark.parquet": b"second"}


def test_a_state_that_does_not_come_down_stops_the_restore(work, hub, fresh):
    assert tool(work, hub, "publish").returncode == 0
    result = tool(fresh, hub, "restore", FAKE_FAILS="release download state")
    assert result.returncode != 0
    assert not (fresh / "state").exists()


def test_restore_never_writes_over_a_state_that_is_here(work, hub):
    seed(hub, "state", {"state-ar-0001.tar.gz": kept("ar", "kept")}, draft=True)
    result = tool(work, hub, "restore")
    assert result.returncode != 0
    assert not (work / "state" / "ar" / "mark.parquet").exists()


def test_only_the_two_newest_states_stay(work, hub):
    held = {
        "state-ar-0001.tar.gz": kept("ar", "first"),
        "state-ar-0002.tar.gz": kept("ar", "second"),
        "state-ar-0003.tar.gz": b"cut short",
        "state-en-0001.tar.gz": kept("en", "another profile"),
    }
    seed(hub, "state", held, draft=True, cut_short="state-ar-0003.tar.gz")
    assert tool(work, hub, "publish").returncode == 0
    assert assets(hub, "state") == ["state-ar-0002.tar.gz", "state-ar-0004.tar.gz", "state-en-0001.tar.gz"]


def test_the_dataset_holds_the_newest_release_and_nothing_older(work, hub):
    build(work, "--keep", "11")
    latest = hub / "dataset" / "main" / "ar" / "latest"
    gone, other = (
        latest / "pools" / "gone.parquet",
        hub / "dataset" / "main" / "en" / "latest" / "things.parquet",
    )
    for file in (gone, other):
        file.parent.mkdir(parents=True)
        file.write_bytes(b"from before")

    result = tool(work, hub, "publish")
    assert result.returncode == 0, result.stderr
    assert files(latest) == files(work / "out" / "ar" / "release-0002")
    assert other.exists()
    card = hub / "dataset" / "main" / "README.md"
    assert card.read_bytes() == (ROOT / "docs" / "dataset-card.md").read_bytes()


def test_a_trial_goes_to_its_own_branch_of_the_dataset(work, hub):
    assert tool(work, hub, "publish", HF_REVISION="trial").returncode == 0
    assert [branch.name for branch in (hub / "dataset").iterdir()] == ["trial"]


@pytest.mark.parametrize("missing", ["HF_DATASET", "HF_TOKEN"])
def test_without_a_dataset_or_a_token_nothing_goes_to_hugging_face(work, hub, missing):
    result = tool(work, hub, "publish", **{missing: ""})
    assert result.returncode == 0, result.stderr
    assert assets(hub, "ar-0001") == RELEASE
    assert not (hub / "dataset").exists()
