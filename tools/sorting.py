"""Sorts what a state holds again, with the code and the profile as they are. Asks no source, writes no table.

It judges a change to a rule on real data. Save the sorting, make the change, then ask what moved:

    uv run python tools/sorting.py --profile profiles/reference-ar.yaml --state state/reference-ar > before.tsv
    uv run python tools/sorting.py --profile profiles/reference-ar.yaml --state state/reference-ar --since before.tsv

The first prints a line for each candidate item, most-viewed first: its ID, its views, its name, and its kind
and category or why it was dropped. The second prints the items sorted another way since, then a count of
each move. Nothing is cut unless `--keep` says so: under a cut, one thing changing kind pushes another out.
"""

import sys
from collections import Counter
from pathlib import Path
from typing import Annotated

import typer

from trivium.profile import Profile, load_profile
from trivium.state import State
from trivium.tables import refuse_old
from trivium.things.build import sort_things, stored_months


def sorting(state: State, profile: Profile, keep: int) -> dict[str, tuple[float, str, str]]:
    """Each candidate item's views, name and verdict."""
    things, dropped = sort_things(state, profile, stored_months(state, profile), keep)
    views: Counter[str] = Counter()
    most: dict[str, dict] = {}
    said: dict[str, str] = {}
    for row in dropped:
        if not (qid := row["qid"]):
            continue
        views[qid] += row["views"]
        if qid not in most or row["views"] > most[qid]["views"]:
            most[qid] = row
        # A page left out before the rules comes first, so what the rules said of its item is what stays.
        said[qid] = row["reason"] + (f" [{row['detail']}]" if row["detail"] else "")
    found = {qid: (views[qid], most[qid]["title"], said[qid]) for qid in said}
    for thing in things:
        name = next((name["name"] for name in thing["names"].values() if name), "")
        verdict = f"{thing['kind']} ({thing['category']})"
        found[thing["id"].removeprefix("wd:")] = (thing["fame_parts"]["views"], name, verdict)
    return found


def main(
    profile: Annotated[Path, typer.Option(help="The profile to sort for.")],
    state: Annotated[Path, typer.Option(help="The state to read.")],
    since: Annotated[Path | None, typer.Option(help="A sorting saved earlier: print what moved.")] = None,
    keep: Annotated[int, typer.Option(help="Cut at this many things.")] = sys.maxsize,
) -> None:
    store = State(state)
    refuse_old(store)
    found = sorting(store, load_profile(profile), keep)
    order = sorted(found, key=lambda qid: (-found[qid][0], qid))
    if since is None:
        for qid in order:
            views, name, verdict = found[qid]
            typer.echo(f"{qid}\t{views:.0f}\t{name}\t{verdict}")
        return
    lines = (line.split("\t") for line in since.read_text(encoding="utf-8").splitlines())
    before = {qid: verdict for qid, _, _, verdict in lines}
    moves: Counter[tuple[str, str]] = Counter()
    for qid in order:
        views, name, verdict = found[qid]
        old = before.get(qid, "absent")
        if old != verdict:
            typer.echo(f"{views:>12,.0f}  {name}: {old} -> {verdict}")
            moves[(old.partition(" [")[0], verdict.partition(" [")[0])] += 1
    typer.echo(f"{sum(moves.values())} moved")
    for (old, new), count in moves.most_common():
        typer.echo(f"{count:>6}  {old} -> {new}")


if __name__ == "__main__":
    typer.run(main)
