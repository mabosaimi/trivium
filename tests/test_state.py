from datetime import UTC, datetime

import duckdb
import pytest

from trivium.state import MissingTable, State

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


def page(page_id, title, wiki="ar.wikipedia"):
    return {"wiki": wiki, "page_id": page_id, "title": title}


def stored(s):
    return s.con.sql(f"select wiki, page_id, title from {s.table('pages')} order by all").fetchall()


def test_merge_replaces_rows_with_the_same_key(tmp_path):
    s = State(tmp_path)
    s.write("pages", [page(1, "old"), page(2, "kept"), page(1, "other wiki", wiki="en.wikipedia")], COLS)
    assert s.merge("pages", [page(1, "new"), page(3, "added")], COLS, ["wiki", "page_id"]) == 4
    assert stored(s) == [
        ("ar.wikipedia", 1, "new"),
        ("ar.wikipedia", 2, "kept"),
        ("ar.wikipedia", 3, "added"),
        ("en.wikipedia", 1, "other wiki"),
    ]


def test_merge_into_a_table_that_is_not_there_creates_it(tmp_path):
    s = State(tmp_path)
    assert s.merge("pages", [page(1, "first")], COLS, ["wiki", "page_id"]) == 1
    assert stored(s) == [("ar.wikipedia", 1, "first")]


def test_merge_leaves_only_the_table(tmp_path):
    s = State(tmp_path)
    s.write("pages", [page(1, "old")], COLS)
    s.merge("pages", [page(1, "new")], COLS, ["wiki", "page_id"])
    assert files(tmp_path) == ["pages.parquet"]


def test_a_failed_merge_keeps_the_old_table(tmp_path):
    s = State(tmp_path)
    s.write("pages", [page(1, "old")], COLS)
    with pytest.raises(duckdb.Error):
        s.merge("pages", [page("not a number", "new")], COLS, ["wiki", "page_id"])
    assert stored(s) == [("ar.wikipedia", 1, "old")]
    assert files(tmp_path) == ["pages.parquet"]


def test_a_table_not_stored_yet_can_read_as_empty(tmp_path):
    s = State(tmp_path)
    shape = {"id": "BIGINT", "tags": "VARCHAR[]", "rank": "VARCHAR"}
    empty = s.con.sql(f"select * from {s.table('later', shape)} as later")
    assert (empty.columns, [str(kind) for kind in empty.types]) == (
        ["id", "tags", "rank"],
        ["BIGINT", "VARCHAR[]", "VARCHAR"],
    )
    assert empty.fetchall() == [] and not s.exists("later")
    s.write("later", [{"id": 7, "tags": ["a"], "rank": "x"}], shape)
    assert s.con.sql(f"select * from {s.table('later', shape)}").fetchall() == [(7, ["a"], "x")]


def test_a_table_not_stored_is_an_error_that_names_it(tmp_path):
    with pytest.raises(MissingTable, match="^the state holds no pools/names table$"):
        State(tmp_path).table("pools/names")
