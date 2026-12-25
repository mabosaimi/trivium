"""Keeps a profile's state between reference runs, and publishes what a run built.

    restore <profile>   gets the last kept state, into state/<profile> and out/<profile>
    publish <profile>   keeps the new state, then publishes

Run it from the folder that holds `state/` and `out/`. `gh` needs `GH_TOKEN`. With `HF_DATASET` and
`HF_TOKEN` set, the newest release is also copied to that Hugging Face dataset, or to its branch
`HF_REVISION`.

A kept state holds the tables, the last release folder and every folder GitHub has no release of, so
keeping it is the step that counts. Whatever fails after it, the next run restores the folders and
finishes the job: it makes the GitHub releases that are missing, copies the newest again and logs
what `releases.log` lacks. A failure before it leaves the last kept state.

`publish` prints what goes in the release log: a line for each of the profile's GitHub releases the
log lacks, and one that says nothing changed when the run made none.
"""

import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from datetime import UTC, datetime
from pathlib import Path

CARD = Path(__file__).resolve().parent.parent / "docs" / "dataset-card.md"
LOG = Path("releases.log")
# The GitHub release that holds the kept states. It stays a draft, which only people who can write to
# the repo can download: a state lists the pages that were dropped, adult titles among them. Published
# by a slip, it stops every run until it is a draft again.
STATE = "state"
STATE_NOTES = (
    "The engine's tables between reference runs, kept by tools/publish.py. Not a release of the data."
)


def say(text: str) -> None:
    sys.stderr.write(text + "\n")


def run(*command: str) -> str:
    return subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True).stdout


def listing() -> list[dict]:
    """Every release of the repo, drafts too. Stops the run when the one that holds the states is open."""
    pages = json.loads(
        run("gh", "api", "--paginate", "--slurp", "repos/{owner}/{repo}/releases?per_page=100")
    )
    releases = [release for page in pages for release in page]
    if any(release["tag_name"] == STATE and not release["draft"] for release in releases):
        sys.exit(
            f"the `{STATE}` release is no longer a draft, so anyone who can read the repo can download the "
            f"states in it: `gh release edit {STATE} --draft` makes it one again"
        )
    return releases


def states(releases: list[dict], profile: str) -> list[tuple[int, str, bool]]:
    """The profile's kept states, oldest first: number, file name, and whether it arrived whole."""
    name = re.compile(rf"state-{re.escape(profile)}-(\d+)\.tar\.gz")
    assets = [asset for release in releases if release["tag_name"] == STATE for asset in release["assets"]]
    found = [(name.fullmatch(asset["name"]), asset) for asset in assets]
    return sorted(
        (int(match[1]), asset["name"], asset["state"] == "uploaded") for match, asset in found if match
    )


def restore(profile: str) -> None:
    here = Path("state") / profile
    if here.exists():
        sys.exit(f"{here} is already here, and a restore never writes over a state")
    whole = [name for _, name, arrived in states(listing(), profile) if arrived]
    if not whole:
        say(f"{profile}: no state kept yet")
        return
    with tempfile.TemporaryDirectory() as scratch:
        run("gh", "release", "download", STATE, "--pattern", whole[-1], "--dir", scratch)
        with tarfile.open(Path(scratch) / whole[-1]) as packed:
            packed.extractall(".", filter="data")
    say(f"{profile}: restored {whole[-1]}")


def nameless(member: tarfile.TarInfo) -> tarfile.TarInfo:
    """A file's owner goes into an archive with it, and a release packed by hand is public all the same."""
    member.uid = member.gid = 0
    member.uname = member.gname = ""
    return member


def keep(profile: str, releases: list[dict], folders: list[Path]) -> None:
    """Uploads the state and these release folders as one file. That one and the one before it stay."""
    before = states(releases, profile)
    name = f"state-{profile}-{max((number for number, *_ in before), default=0) + 1:04d}.tar.gz"
    with tempfile.TemporaryDirectory() as scratch:
        packed = Path(scratch) / name
        with tarfile.open(packed, "w:gz", compresslevel=1) as tar:
            for path in (Path("state") / profile, *folders):
                tar.add(path, filter=nameless)
        if not any(release["tag_name"] == STATE for release in releases):
            run("gh", "release", "create", STATE, "--draft", "--title", STATE, "--notes", STATE_NOTES)
        run("gh", "release", "upload", STATE, str(packed))
    stay = [old for _, old, arrived in before if arrived][-1:]
    for _, old, _ in before:
        if old not in stay:
            run("gh", "release", "delete-asset", STATE, old, "--yes")
    say(f"{profile}: kept {name}")


def manifest_of(folder: Path) -> dict:
    return json.loads((folder / "manifest.json").read_text(encoding="utf-8"))


def on_github(tag: str) -> dict:
    """The manifest of a release GitHub has."""
    return json.loads(run("gh", "release", "download", tag, "--pattern", "manifest.json", "--output", "-"))


def line(profile: str, manifest: dict) -> str:
    """A release as the log has it."""
    made = f"{manifest['built_at'][:10]} {profile} {manifest['release']:04d} {manifest['content_hash']}"
    return f"{made} things={manifest['counts']['things']}"


def published(profile: str, folder: Path, releases: list[dict]) -> bool:
    """Whether GitHub has this release. Stops the run when it has another under the same number."""
    manifest = manifest_of(folder)
    tag = f"{profile}-{manifest['release']:04d}"
    if not any(release["tag_name"] == tag and not release["draft"] for release in releases):
        return False
    if on_github(tag)["content_hash"] != manifest["content_hash"]:
        sys.exit(f"{tag} is on GitHub with other content, and a release is never written over")
    return True


def unlogged(profile: str, releases: list[dict]) -> list[str]:
    """The lines of the profile's GitHub releases that the log lacks: a run made them and then failed."""
    rows = LOG.read_text(encoding="utf-8").splitlines() if LOG.exists() else []
    logged = {tuple(row.split()[1:3]) for row in rows}
    tag = re.compile(rf"{re.escape(profile)}-(\d{{4}})")
    made = sorted(release["tag_name"] for release in releases if not release["draft"])
    lacking = [name for name in made if (match := tag.fullmatch(name)) and (profile, match[1]) not in logged]
    return [line(profile, on_github(name)) for name in lacking]


def release(profile: str, folder: Path) -> str:
    """Makes the GitHub release of a release folder. Returns its line for the log."""
    manifest = manifest_of(folder)
    number, notes = f"{manifest['release']:04d}", line(profile, manifest)
    about = ["--title", f"{profile} {number}", "--notes", notes]
    if commit := os.environ.get("GITHUB_SHA"):
        about += ["--target", commit]
    with tempfile.TemporaryDirectory() as scratch:
        packed = Path(scratch) / f"{profile}-{folder.name}.tar.gz"
        with tarfile.open(packed, "w:gz") as tar:
            tar.add(folder, arcname=folder.name, filter=nameless)
        files = [str(packed), str(folder / "manifest.json")]
        run("gh", "release", "create", f"{profile}-{number}", *files, *about)
    return notes


def mirror(profile: str, folder: Path) -> None:
    """Makes `<profile>/latest` in the dataset equal to a release folder."""
    dataset, branch = os.environ.get("HF_DATASET"), os.environ.get("HF_REVISION")
    if not (dataset and os.environ.get("HF_TOKEN")):
        say("no HF_DATASET or no HF_TOKEN: nothing goes to Hugging Face")
        return
    # --private counts only when the dataset is not there yet: the command then makes it, public if not told.
    where = ["--repo-type", "dataset", "--private", *(["--revision", branch] if branch else [])]
    message = f"{profile} release {folder.name.removeprefix('release-')}"
    target = f"{profile}/latest"
    run("hf", "upload", dataset, str(folder), target, *where, "--delete", "*", "--commit-message", message)
    run("hf", "upload", dataset, str(CARD), "README.md", *where, "--commit-message", "dataset card")
    say(f"{profile}: {folder.name} is {dataset}/{target}")


def publish(profile: str) -> None:
    releases = listing()
    folders = sorted((Path("out") / profile).glob("release-[0-9][0-9][0-9][0-9]"))
    new = [folder for folder in folders if not published(profile, folder, releases)]
    keep(profile, releases, sorted({*new, *folders[-1:]}))
    for lost in unlogged(profile, releases):
        sys.stdout.write(lost + "\n")
    for folder in new:
        sys.stdout.write(release(profile, folder) + "\n")
        sys.stdout.flush()
    if not folders:
        return
    if not new:
        number = folders[-1].name.removeprefix("release-")
        sys.stdout.write(f"{datetime.now(UTC).date()} {profile} unchanged ({number})\n")
    mirror(profile, folders[-1])


if __name__ == "__main__":
    command, profile = sys.argv[1:]
    try:
        {"restore": restore, "publish": publish}[command](profile)
    except subprocess.CalledProcessError as error:
        sys.exit(f"{command} stopped: `{' '.join(error.cmd[:3])}` failed")
