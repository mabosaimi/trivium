"""Stands in for `gh` and `hf` in the publish tests. Releases and a dataset are folders under FAKE_HUB.

It knows only the calls `tools/publish.py` makes, and stops on any other.
"""

import fnmatch
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(os.environ["FAKE_HUB"])
LISTING = ROOT / "releases.json"
FLAGS = {"--paginate", "--slurp", "--draft", "--yes", "--private"}


def split(args: list[str]) -> tuple[list[str], dict[str, str]]:
    """The plain arguments, and the options by name. An option outside FLAGS takes the next argument."""
    plain, named = [], {}
    rest = iter(args)
    for arg in rest:
        if not arg.startswith("--"):
            plain.append(arg)
        elif arg in FLAGS:
            named[arg] = ""
        else:
            named[arg] = next(rest)
    return plain, named


def gh(plain: list[str], named: dict[str, str]) -> None:
    releases = json.loads(LISTING.read_text()) if LISTING.exists() else []

    def find(tag: str) -> dict:
        for release in releases:
            if release["tag_name"] == tag:
                return release
        sys.exit("release not found")

    def attach(release: dict, files: list[str]) -> None:
        for file in map(Path, files):
            if any(asset["name"] == file.name for asset in release["assets"]):
                sys.exit(f"asset under the same name already exists: [{file.name}]")
            target = ROOT / "assets" / release["tag_name"] / file.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(file, target)
            release["assets"].append({"name": file.name, "state": "uploaded"})

    match plain:
        case ["api", "repos/{owner}/{repo}/releases?per_page=100"] if {
            "--paginate",
            "--slurp",
        } <= named.keys():
            sys.stdout.write(json.dumps([releases]))
            return
        case ["release", "create", tag, *files]:
            if any(release["tag_name"] == tag and not release["draft"] for release in releases):
                sys.exit("a release with the same tag name already exists")
            release = {"tag_name": tag, "draft": "--draft" in named, "body": named["--notes"], "assets": []}
            releases.append(release)
            attach(release, files)
        case ["release", "upload", tag, *files]:
            attach(find(tag), files)
        case ["release", "download", tag]:
            names = [a["name"] for a in find(tag)["assets"] if fnmatch.fnmatch(a["name"], named["--pattern"])]
            if not names:
                sys.exit("no assets match the file pattern")
            for name in names:
                source = ROOT / "assets" / tag / name
                if named.get("--output") == "-":
                    sys.stdout.write(source.read_text(encoding="utf-8"))
                else:
                    shutil.copy(source, Path(named["--dir"]) / name)
            return
        case ["release", "delete-asset", tag, name] if "--yes" in named:
            release = find(tag)
            release["assets"] = [asset for asset in release["assets"] if asset["name"] != name]
            (ROOT / "assets" / tag / name).unlink()
        case _:
            sys.exit(f"the fake gh does not know: {plain} {named}")
    LISTING.write_text(json.dumps(releases))


def hf(plain: list[str], named: dict[str, str]) -> None:
    match plain:
        case ["upload", _, source, target] if named.get("--repo-type") == "dataset" and "--private" in named:
            branch = ROOT / "dataset" / named.get("--revision", "main")
            if Path(source).is_file():
                (branch / target).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(source, branch / target)
                return
            # As the real one: a pattern is matched against the path under the target folder.
            for old in [file for file in (branch / target).rglob("*") if file.is_file()]:
                if fnmatch.fnmatch(old.relative_to(branch / target).as_posix(), named.get("--delete", "")):
                    old.unlink()
            shutil.copytree(source, branch / target, dirs_exist_ok=True)
        case _:
            sys.exit(f"the fake hf does not know: {plain} {named}")


if __name__ == "__main__":
    host, *args = sys.argv[1:]
    plain, named = split(args)
    if (fails := os.environ.get("FAKE_FAILS")) and " ".join(plain).startswith(fails):
        sys.exit("told to fail")
    {"gh": gh, "hf": hf}[host](plain, named)
