import json
import os
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

import duckdb

RUNS = {
    "command": "VARCHAR",
    "ok": "BOOLEAN",
    "counts": "VARCHAR",
    "started": "VARCHAR",
    "finished": "VARCHAR",
}


def quote(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def stamp(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class State:
    def __init__(self, root: Path):
        self.root = root
        self.con = duckdb.connect(config={"threads": 1})

    def path(self, name: str) -> Path:
        return self.root / f"{name}.parquet"

    def exists(self, name: str) -> bool:
        return self.path(name).exists()

    def table(self, name: str) -> str:
        return f"read_parquet({quote(str(self.path(name)))})"

    def write(self, name: str, rows: Iterable[dict] | str, columns: dict[str, str] | None = None) -> int:
        target = self.path(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        new = target.with_name(target.name + ".new")
        lines = target.with_name(target.name + ".rows")
        try:
            query = rows if isinstance(rows, str) else self._rows_query(rows, columns, lines)
            (count,) = self.con.execute(f"copy ({query}) to {quote(str(new))} (format parquet)").fetchone()
            os.replace(new, target)
            return count
        finally:
            new.unlink(missing_ok=True)
            lines.unlink(missing_ok=True)

    def _rows_query(self, rows: Iterable[dict], columns: dict[str, str] | None, lines: Path) -> str:
        if not columns:
            raise ValueError("rows need their columns")
        written = 0
        with lines.open("w", encoding="utf-8") as out:
            for row in rows:
                out.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
                written += 1
        if not written:
            empty = ", ".join(f'cast(null as {kind}) as "{name}"' for name, kind in columns.items())
            return f"select {empty} where false"
        shape = ", ".join(f"{quote(name)}: {quote(kind)}" for name, kind in columns.items())
        return f"select * from read_json({quote(str(lines))}, format = 'newline_delimited', columns = {{{shape}}})"

    def log_run(self, command: str, ok: bool, counts: dict, started: datetime, finished: datetime) -> None:
        old = self.con.sql(f"select * from {self.table('runs')}").fetchall() if self.exists("runs") else []
        row = {
            "command": command,
            "ok": ok,
            "counts": json.dumps(counts, separators=(",", ":"), sort_keys=True),
            "started": stamp(started),
            "finished": stamp(finished),
        }
        self.write("runs", [dict(zip(RUNS, r)) for r in old] + [row], RUNS)
