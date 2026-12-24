from datetime import UTC, datetime

import duckdb
import pytest

from trivium.state import State

COLS = {"wiki": "VARCHAR", "page_id": "BIGINT", "title": "VARCHAR"}


def files(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


def test_round_trip(tmp_path):
    s = State(tmp_path)
    assert s.write("pages", [{"wiki": "ar.wikipedia", "page_id": 7087, "title": "قناة الجزيرة"}], COLS) == 1
    assert s.exists("pages") and not s.exists("things")
    assert s.con.execute(f"select title from {s.table('pages')} where page_id = 7087").fetchone() == (
        "قناة الجزيرة",
    )


def test_nested_columns_and_subfolders(tmp_path):
    s = State(tmp_path)
    cols = {
        "id": "VARCHAR",
        "regions": "VARCHAR[]",
        "names": "STRUCT(ar STRUCT(name VARCHAR, accept VARCHAR[]))",
    }
    row = {
        "id": "wd:Q73965",
        "regions": ["SA"],
        "names": {"ar": {"name": "نادي الهلال", "accept": ["الهلال"]}},
    }
    s.write("pools/x", [row], cols)
    assert s.con.execute(f"select names.ar.name, regions[1] from {s.table('pools/x')}").fetchone() == (
        "نادي الهلال",
        "SA",
    )
    assert (tmp_path / "pools" / "x.parquet").exists()


def test_rows_can_be_a_generator(tmp_path):
    assert State(tmp_path).write("n", ({"a": i} for i in range(5000)), {"a": "BIGINT"}) == 5000


def test_write_from_a_query(tmp_path):
    assert State(tmp_path).write("n", "select 1 as a union all select 2") == 2


def test_no_rows_still_writes_the_columns(tmp_path):
    s = State(tmp_path)
    assert s.write("pages", [], COLS) == 0
    assert s.con.execute(f"select count(*), count(title) from {s.table('pages')}").fetchone() == (0, 0)


def test_a_failed_write_keeps_the_old_table(tmp_path):
    s = State(tmp_path)
    s.write("n", "select 1 as a")
    with pytest.raises(duckdb.Error):
        s.write("n", "select * from no_such_table")
    assert s.con.sql(f"select a from {s.table('n')}").fetchall() == [(1,)]
    assert files(tmp_path) == ["n.parquet"]


def test_a_row_that_does_not_fit_keeps_the_old_table(tmp_path):
    s = State(tmp_path)
    s.write("n", "select 1 as a")
    with pytest.raises(duckdb.Error):
        s.write("n", [{"a": "not a number"}], {"a": "BIGINT"})
    assert s.con.sql(f"select a from {s.table('n')}").fetchall() == [(1,)]
    assert files(tmp_path) == ["n.parquet"]


def test_run_log_keeps_every_run(tmp_path):
    s = State(tmp_path)
    t0 = datetime(2026, 12, 24, 3, 0, tzinfo=UTC)
    t1 = datetime(2026, 12, 24, 3, 5, tzinfo=UTC)
    s.log_run("fame", True, {"months": 12, "kept": 3}, t0, t1)
    s.log_run("things", False, {}, t1, t1)
    rows = s.con.sql(f"select command, ok, counts, started, finished from {s.table('runs')}").fetchall()
    assert rows == [
        ("fame", True, '{"kept":3,"months":12}', "2026-12-24T03:00:00Z", "2026-12-24T03:05:00Z"),
        ("things", False, "{}", "2026-12-24T03:05:00Z", "2026-12-24T03:05:00Z"),
    ]
