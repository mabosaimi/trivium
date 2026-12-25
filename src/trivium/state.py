import json
import os
from collections.abc import Iterable, Sequence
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


class MissingTable(LookupError):
    """A table that an earlier command writes is not in the state."""


def quote(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def _empty(columns: dict[str, str]) -> str:
    shape = ", ".join(f'cast(null as {kind}) as "{name}"' for name, kind in columns.items())
    return f"select {shape} where false"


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

    def table(self, name: str, columns: dict[str, str] | None = None) -> str:
        """SQL that reads the table. Given its columns, a table not stored yet reads as empty."""
        if self.exists(name):
            return f"read_parquet({quote(str(self.path(name)))})"
        if not columns:
            raise MissingTable(f"the state holds no {name} table")
        return f"({_empty(columns)})"

    def columns(self, name: str) -> list[str]:
        """The names of a stored table's columns."""
        described = self.con.execute(f"describe select * from {self.table(name)}").fetchall()
        return [column for column, *_ in described]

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

    def merge(self, name: str, rows: Iterable[dict], columns: dict[str, str], key: Sequence[str]) -> int:
        """Writes the rows into a table, each replacing the stored row with the same key."""
        if not self.exists(name):
            return self.write(name, rows, columns)
        incoming = f"{name}.incoming"
        try:
            self.write(incoming, rows, columns)
            chosen = ", ".join(f'"{column}"' for column in columns)
            using = ", ".join(f'"{column}"' for column in key)
            # Each side needs an alias: DuckDB 2.0 cannot join two bare read_parquet calls.
            return self.write(
                name,
                f"select {chosen} from {self.table(name)} as stored "
                f"anti join {self.table(incoming)} as incoming using ({using}) "
                f"union all select {chosen} from {self.table(incoming)}",
            )
        finally:
            self.path(incoming).unlink(missing_ok=True)

    def _rows_query(self, rows: Iterable[dict], columns: dict[str, str] | None, lines: Path) -> str:
        if not columns:
            raise ValueError("rows need their columns")
        written = 0
        with lines.open("w", encoding="utf-8") as out:
            for row in rows:
                out.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
                written += 1
        if not written:
            return _empty(columns)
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
