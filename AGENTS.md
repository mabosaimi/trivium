# For agents

`docs/design.md` is the spec. Read the part you are changing first.

## Check

`tools/check.sh` must pass before every commit. Do not pipe it: a pipe hides its exit code. `uv run ruff format .` fixes the formatting it complains about.

Code that talks to a source also runs once against the real one, into a scratch state folder, before it is done. The fakes in the tests know only what was put in them.

## Writing

- Short. Say a thing once.
- No em-dash or en-dash. The check covers files; commit messages are on you.
- A comment says why, and only when the code cannot. No docstring that repeats a signature.
- Docs say what the design is, not how it was reached or who chose it.
- Commits: `type(scope): subject`, lowercase, no trailing period, no trailers.

## Rules a check cannot hold

- No app that uses the engine is named or special-cased: not in code, data, profiles, tests, docs or commit messages.
- A new dependency needs its reason in the commit message.
- Treat every commit as public: no private data, nothing fetched. The check catches local paths.

## Traps

- DuckDB is 2.x and its Python API is not 1.x's. `con.sql(...)` gives a lazy relation with no `fetchone`. For one row use `con.execute(sql).fetchone()`.
- Two `state.table(...)` in one join each need an alias: `{a} as x join {b} as y`. DuckDB 2.0 refuses bare ones, and for a semi or anti join its error talks about a missing FROM clause.
- `sum` of a BIGINT is a HUGEINT. Cast it back before it is stored, or the column's type drifts without an error.
- A temporary table or view belongs to the cursor that made it. Another cursor of the same connection does not see it.
- `checks.py` sits beside the folder `checks/`, which holds only SQL. An `__init__.py` in that folder would hide the module.
- An entry point in `pyproject.toml` exists only after `uv sync`.
- `docs/contract/` is generated. After changing `contract.py`, run `uv run trivium schema --out docs/contract`.
- A MediaWiki reply over the size limit leaves whole entries out and says so only under `warnings`. Compare what came back with what was asked, as `wikidata._ask` does.
- Ruff sorts an import of a module that does not exist yet among the third-party ones. Tests come first here, so run `uv run ruff check --fix` again once the module is written.

## This file

Add a line when an agent got something wrong or had to learn it the hard way, in the same commit. Delete a line when it stops being true or when `tools/check.sh` can enforce it.
