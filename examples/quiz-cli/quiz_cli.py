"""Shows names from a release and records who got them. Reads the release's files and nothing else."""

import argparse
import gzip
import json
import random
import secrets
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

FORMAT = 1


def read_lines(path: Path) -> list[dict]:
    with gzip.open(path, "rt", encoding="utf-8") as lines:
        return [json.loads(line) for line in lines]


def draw(pool: list[dict], count: int, seed: int | None) -> list[str]:
    """Items in a random order that favours the heavier, with no repeats."""
    rng = random.Random(seed)
    keyed = [(rng.random() ** (1 / row["weight"]), row["item"]) for row in pool if row["weight"] > 0]
    return [item for _, item in sorted(keyed, reverse=True)[:count]]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, required=True, help="a release folder")
    parser.add_argument("--pool", required=True, help="the pool to draw from")
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--answers", type=Path, required=True, help="the file to add answer records to")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--lang", help="defaults to the release's first language")
    args = parser.parse_args()

    manifest = json.loads((args.release / "manifest.json").read_text(encoding="utf-8"))
    if manifest["format"] != FORMAT:
        sys.stderr.write(
            f"this release is format {manifest['format']}, and only format {FORMAT} is understood\n"
        )
        return 2
    lang = args.lang or manifest["languages"][0]
    names = {
        thing["id"]: thing["names"][lang]["name"]
        for thing in read_lines(args.release / "things.jsonl.gz")
        if lang in thing["names"]
    }
    pool = [
        row for row in read_lines(args.release / "pools" / f"{args.pool}.jsonl.gz") if row["item"] in names
    ]
    session = secrets.token_hex(4)
    shown = got = 0
    for item in draw(pool, args.rounds, args.seed):
        sys.stdout.write(names[item] + "\n")
        sys.stdout.flush()
        began = time.monotonic()
        key = sys.stdin.readline()
        if not key:
            break
        correct = int(key.strip() == "g")
        record = {
            "v": 1,
            "item": item,
            "release": manifest["release"],
            "session": session,
            "day": datetime.now(UTC).date().isoformat(),
            "asked": 1,
            "answered": 1,
            "correct": correct,
            "shown": [],
            "picks": {},
            "guesses": None,
            "ms": round((time.monotonic() - began) * 1000),
            "fun": 0,
            "boring": 0,
            "reports": 0,
            "signals": {},
        }
        with args.answers.open("a", encoding="utf-8") as out:
            out.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
        shown += 1
        got += correct
    sys.stdout.write(f"{got} of {shown} got\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
