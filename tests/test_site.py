"""`tools/site.py`, run as the explorer's workflow runs it, on what `tools/publish.py` published.

`gh` is stood in for by `fake_hub.py`. What GitHub Pages makes of the folder is seen only there.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

import yaml
from typer.testing import CliRunner

from trivium.cli import app

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "examples" / "explorer"
WORKFLOWS = ROOT / ".github" / "workflows"


def files(folder: Path) -> dict[str, bytes]:
    return {
        file.relative_to(folder).as_posix(): file.read_bytes() for file in folder.rglob("*") if file.is_file()
    }


def tool(name: str, work: Path, hub: Path, *args: str) -> subprocess.CompletedProcess:
    env = {"PATH": f"{hub / 'bin'}{os.pathsep}{os.environ['PATH']}", "FAKE_HUB": str(hub)}
    command = [sys.executable, str(ROOT / "tools" / name), *args]
    return subprocess.run(command, cwd=work, env=env, capture_output=True, text=True, check=False)


def release(work: Path, hub: Path, profile: str, *more: str) -> Path:
    """Publishes the sample under a profile's name, as a reference run would. Returns its folder."""
    places = ["--state", str(work / "state" / profile), "--out", str(work / "out" / profile)]
    source = ["--profile", "fixtures/profile-ar.yaml", "--fixtures", "fixtures", "--now", "2026-12-24"]
    result = CliRunner().invoke(app, ["run", *source, *places, *more])
    assert result.exit_code == 0, result.output
    done = tool("publish.py", work, hub, "publish", profile)
    assert done.returncode == 0, done.stderr
    return max((work / "out" / profile).glob("release-*"))


def test_the_site_is_the_page_beside_the_newest_release_of_each_profile(tmp_path, hub):
    release(tmp_path, hub, "reference-ar")
    newest = release(tmp_path, hub, "reference-ar", "--keep", "11")
    assert newest.name == "release-0002"
    done = tool("site.py", tmp_path, hub, "site")
    assert done.returncode == 0, done.stderr
    site = tmp_path / "site"
    # The English profile has no release here: its folder is left out, and the page goes on without it.
    assert [folder.name for folder in (site / "releases").iterdir()] == ["reference-ar"]
    assert files(site / "releases" / "reference-ar") == files(newest)
    assert files(PAGE).items() <= files(site).items()


def test_the_page_looks_for_the_release_of_each_profile():
    page = (PAGE / "index.html").read_text(encoding="utf-8")
    (listed,) = re.findall(r'<meta name="trivium:releases" content="([^"]*)"', page)
    profiles = sorted(file.stem for file in (ROOT / "profiles").glob("*.yaml"))
    assert sorted(listed.split()) == [f"releases/{profile}/" for profile in profiles]


def test_the_site_is_published_when_the_reference_run_ends():
    reference = yaml.safe_load((WORKFLOWS / "reference.yml").read_text(encoding="utf-8"))
    explorer = yaml.safe_load((WORKFLOWS / "explorer.yml").read_text(encoding="utf-8"))
    # YAML reads the key `on` as true. A run is followed by its name, and a renamed one by nothing.
    assert explorer[True]["workflow_run"]["workflows"] == [reference["name"]]
