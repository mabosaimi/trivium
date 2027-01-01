"""Gathers the explorer's site: the page, and beside it the newest release of each profile.

    site <folder>   writes the folder, which must not be there yet

The page is `examples/explorer/`. Each profile in `profiles/` that has a release on GitHub gets its
newest one as `releases/<profile>/`, and one that has none is left out. `gh` needs `GH_TOKEN`, and a
repo to ask: the clone's, or `GH_REPO`. Nothing is changed on GitHub.
"""

import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "examples" / "explorer"


def say(text: str) -> None:
    sys.stderr.write(text + "\n")


def run(*command: str) -> str:
    return subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True).stdout


def newest(profile: str, releases: list[dict]) -> str | None:
    """The tag of the profile's last release. The release that keeps the states is named otherwise."""
    tag = re.compile(rf"{re.escape(profile)}-\d{{4}}")
    return max((held["tag_name"] for held in releases if tag.fullmatch(held["tag_name"])), default=None)


def gather(site: Path) -> None:
    if site.exists():
        sys.exit(f"{site} is already here, and a site is gathered into a new folder")
    pages = json.loads(
        run("gh", "api", "--paginate", "--slurp", "repos/{owner}/{repo}/releases?per_page=100")
    )
    releases = [held for page in pages for held in page]
    shutil.copytree(PAGE, site)
    (site / "releases").mkdir()
    for profile in sorted(file.stem for file in (ROOT / "profiles").glob("*.yaml")):
        tag = newest(profile, releases)
        if tag is None:
            say(f"{profile}: no release yet")
            continue
        number = tag.removeprefix(f"{profile}-")
        packed = f"{profile}-release-{number}.tar.gz"
        with tempfile.TemporaryDirectory() as scratch:
            run("gh", "release", "download", tag, "--pattern", packed, "--dir", scratch)
            with tarfile.open(Path(scratch) / packed) as tar:
                tar.extractall(scratch, filter="data")
            shutil.move(Path(scratch) / f"release-{number}", site / "releases" / profile)
        say(f"{profile}: {tag}")


if __name__ == "__main__":
    (folder,) = sys.argv[1:]
    try:
        gather(Path(folder))
    except subprocess.CalledProcessError as error:
        sys.exit(f"site stopped: `{' '.join(error.cmd[:3])}` failed")
