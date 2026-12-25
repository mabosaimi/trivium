import logging
import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import httpx
import typer
import yaml
from pydantic import ValidationError

from trivium import __version__
from trivium.checks import KEPT, CheckFailure, run_checks
from trivium.contract import Manifest, write_schemas
from trivium.fixtures import FixtureTransport
from trivium.http import ANONYMOUS, Http, HttpError
from trivium.outputs.release import ChecksFailed, write_release
from trivium.outputs.review import write_review
from trivium.pools import build_pools
from trivium.profile import Profile, load_profile
from trivium.sources.pageviews import (
    DUMPS,
    DumpOrderError,
    IncompleteMonth,
    load_month,
    missing_wikis,
    months_before,
)
from trivium.sources.qrank import load_qrank
from trivium.sources.wiki import resolve_pages
from trivium.sources.wikidata import sync_entities, sync_refs
from trivium.state import MissingTable, State
from trivium.tables import OldState, refuse_old
from trivium.things import build
from trivium.things.kinds import load_kinds
from trivium.things.screening import load_rules, rule_properties

app = typer.Typer(no_args_is_help=True)

ProfileFile = Annotated[Path, typer.Option("--profile", help="The profile to build for.")]
StateFolder = Annotated[Path, typer.Option("--state", help="The folder of tables kept between runs.")]
Now = Annotated[
    datetime | None,
    typer.Option("--now", formats=["%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"], help="Build as of this UTC time."),
]
Contact = Annotated[
    str | None,
    typer.Option("--contact", envvar="TRIVIUM_CONTACT", help="An https:// address for the User-Agent."),
]
Dumps = Annotated[
    str,
    typer.Option(
        "--dumps",
        envvar="TRIVIUM_DUMPS",
        help="A mirror of dumps.wikimedia.org to read the page view files from.",
    ),
]
Fixtures = Annotated[
    Path | None,
    typer.Option("--fixtures", help="Read every source from this folder, not from the network."),
]


class _Echo(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        typer.echo(self.format(record))


@app.callback()
def main() -> None:
    """Builds what an audience knows from open data."""
    log = logging.getLogger("trivium")
    if not log.handlers:
        log.addHandler(_Echo())
        log.setLevel(logging.INFO)


@app.command()
def version() -> None:
    typer.echo(f"trivium {__version__}")


def make_http(contact: str | None, fixtures: Path | None = None) -> Http:
    if fixtures:
        # Files answer at once, so there is nobody to be polite to.
        return Http(transport=FixtureTransport(fixtures), per_minute=60_000_000)
    return Http(contact=contact, token=os.environ.get("WIKIMEDIA_TOKEN") or None)


def _connect(contact: str | None, fixtures: Path | None = None) -> Http:
    try:
        http = make_http(contact, fixtures)
    except ValueError as error:
        raise typer.BadParameter(str(error), param_hint="--contact") from error
    if http.per_minute == ANONYMOUS:
        typer.echo(f"No contact and no token: {ANONYMOUS} requests a minute.")
    return http


@contextmanager
def _one_line(command: str) -> Iterator[None]:
    """Ends the command with one line, not a traceback, when a source or an earlier step lets it down."""
    try:
        yield
    except (
        HttpError,
        httpx.TransportError,
        IncompleteMonth,
        DumpOrderError,
        build.NoMonths,
        MissingTable,
        OldState,
        ChecksFailed,
        FileExistsError,
    ) as error:
        typer.echo(f"{command} failed: {error}", err=True)
        raise typer.Exit(1) from error


def _profile(path: Path) -> Profile:
    try:
        profile = load_profile(path)
        # Here, so that a misspelt kind stops a run before its first download and not hours in.
        load_kinds(profile)
    except ValidationError as error:
        faults = (
            f"{'.'.join(map(str, fault['loc'])) or 'profile'}: {fault['msg']}" for fault in error.errors()
        )
        raise typer.BadParameter(f"{path}: {'; '.join(faults)}", param_hint="--profile") from error
    except (OSError, yaml.YAMLError, ValueError) as error:
        raise typer.BadParameter(f"{path}: {error}", param_hint="--profile") from error
    return profile


def _show(failures: list[CheckFailure]) -> None:
    for failure in failures:
        typer.echo(f"{failure.name}:")
        for row in failure.rows:
            typer.echo(f"  {row}")
        if len(failure.rows) == KEPT:
            typer.echo(f"  and maybe more: these are the first {KEPT} rows")


def _moment(now: datetime | None) -> datetime:
    return now.replace(tzinfo=UTC) if now else datetime.now(UTC)


@app.command()
def fame(
    profile: ProfileFile,
    state: StateFolder,
    now: Now = None,
    full_scan: Annotated[bool, typer.Option("--full-scan", help="Read each file to its end.")] = False,
    max_new_months: Annotated[int | None, typer.Option(help="Stop after this many new months.")] = None,
    contact: Contact = None,
    fixtures: Fixtures = None,
    dumps: Dumps = DUMPS,
) -> None:
    """Loads monthly page views, checked against Wikimedia's totals, and the global ranking."""
    if not dumps.startswith("https://"):
        raise typer.BadParameter("a mirror is an https:// address", param_hint="--dumps")
    settings = _profile(profile)
    today = _moment(now).date()
    http = _connect(contact, fixtures)
    store = State(state)
    window = months_before(today, settings.fame.months)
    loaded = 0
    with _one_line("fame"):
        refuse_old(store)
        for month in reversed(window):
            if loaded == max_new_months:
                break
            wikis = missing_wikis(store, settings.audience.wikis, month)
            if not wikis:
                continue
            if load_month(
                http,
                store,
                wikis,
                month,
                settings.fame.monthly_keep,
                settings.fame.total_tolerance,
                stop_early=not full_scan,
                dumps=dumps,
            ):
                loaded += 1
            elif month == window[-1]:
                typer.echo(f"{month} is not out yet.")
            else:
                raise IncompleteMonth(f"{month}: Wikimedia has no file for this month")
        load_qrank(http, store, today)


@app.command()
def things(
    profile: ProfileFile,
    state: StateFolder,
    now: Now = None,
    candidates: Annotated[int | None, typer.Option(help="Take this many pages from each wiki.")] = None,
    keep: Annotated[int | None, typer.Option(help="Keep this many things.")] = None,
    contact: Contact = None,
    fixtures: Fixtures = None,
) -> None:
    """Names, sorts and screens each wiki's most-read pages into the things the audience knows."""
    settings = _profile(profile)
    try:
        rules = load_rules(settings)
    except ValueError as error:
        raise typer.BadParameter(str(error), param_hint="--profile") from error
    today = _moment(now).date()
    http = _connect(contact, fixtures)
    store = State(state)
    began = datetime.now(UTC)
    counts: dict[str, int] = {}
    ok = False
    try:
        with _one_line("things"):
            refuse_old(store)
            months = build.stored_months(store, settings)
            counts["candidates"] = build.candidates(store, settings, months, candidates)
            counts["resolved"] = sum(
                resolve_pages(http, store, wiki, build.candidate_pages(store, wiki), today)
                for wiki in dict.fromkeys(settings.audience.wikis)
            )
            items = build.article_items(store)
            counts |= sync_entities(http, store, items, settings.audience.languages, today)
            sync_refs(http, store, today, rule_properties(rules), settings.audience.languages)
            counts |= build.build_things(store, settings, months, keep)
        ok = True
    finally:
        store.log_run("things", ok, counts, began, datetime.now(UTC))
    typer.echo("things: " + ", ".join(f"{name} {count:,}" for name, count in counts.items()))


@app.command()
def pools(profile: ProfileFile, state: StateFolder) -> None:
    """Fills the profile's pools from the things table."""
    settings = _profile(profile)
    store = State(state)
    with _one_line("pools"):
        refuse_old(store)
        try:
            counts = build_pools(store, settings)
        except ValueError as error:
            raise typer.BadParameter(str(error), param_hint="--profile") from error
    typer.echo("pools: " + ", ".join(f"{name} {count:,}" for name, count in counts.items()))


@app.command()
def check(profile: ProfileFile, state: StateFolder) -> None:
    """Runs the checks a release must pass. Each prints the rows it should not have found."""
    settings = _profile(profile)
    store = State(state)
    with _one_line("check"):
        refuse_old(store)
        try:
            failures = run_checks(store, settings)
        except ValueError as error:
            raise typer.BadParameter(str(error), param_hint="--profile") from error
    _show(failures)
    if failures:
        raise typer.Exit(1)
    typer.echo("checks ok")


@app.command()
def release(
    profile: ProfileFile,
    state: StateFolder,
    out: Annotated[Path, typer.Option(help="The folder that holds the numbered releases.")],
    now: Now = None,
) -> None:
    """Writes the next numbered release, if the checks pass and something changed."""
    settings = _profile(profile)
    store = State(state)
    with _one_line("release"):
        refuse_old(store)
        try:
            folder = write_release(store, settings, out, _moment(now))
        except ChecksFailed as error:
            _show(error.failures)
            raise
    if folder is None:
        (last,) = store.con.execute(f"select max(number) from {store.table('releases')}").fetchone()
        typer.echo(f"unchanged since release {last:04d}")
        return
    made = Manifest.model_validate_json((folder / "manifest.json").read_text(encoding="utf-8"))
    parts = [f"{made.counts['things']:,} things"]
    if made.pools:
        parts.append("pools " + ", ".join(f"{name} {pool.items:,}" for name, pool in made.pools.items()))
    typer.echo(f"release {made.release:04d}: {', '.join(parts)}, in {folder}")


@app.command()
def sample(
    profile: ProfileFile,
    state: StateFolder,
    out: Annotated[Path, typer.Option(help="The folder to write the sheet into.")],
    now: Now = None,
) -> None:
    """Writes the review sheet: what was kept and what was dropped, for a person to skim."""
    settings = _profile(profile)
    store = State(state)
    with _one_line("sample"):
        refuse_old(store)
        typer.echo(write_review(store, settings, out, _moment(now)))


@app.command()
def run(
    profile: ProfileFile,
    state: StateFolder,
    out: Annotated[Path, typer.Option(help="The folder that holds the releases and the review sheets.")],
    now: Now = None,
    candidates: Annotated[int | None, typer.Option(help="Take this many pages from each wiki.")] = None,
    keep: Annotated[int | None, typer.Option(help="Keep this many things.")] = None,
    full_scan: Annotated[bool, typer.Option("--full-scan", help="Read each file to its end.")] = False,
    max_new_months: Annotated[int | None, typer.Option(help="Stop after this many new months.")] = None,
    contact: Contact = None,
    fixtures: Fixtures = None,
    dumps: Dumps = DUMPS,
) -> None:
    """Runs every step in order: fame, things, pools, the checks and the release, then the review sheet."""
    fame(profile, state, now, full_scan, max_new_months, contact, fixtures, dumps)
    things(profile, state, now, candidates, keep, contact, fixtures)
    pools(profile, state)
    # The release runs the checks itself and writes nothing when one fails.
    release(profile, state, out, now)
    sample(profile, state, out, now)


@app.command()
def schema(out: Annotated[Path, typer.Option(help="The folder to write the JSON Schemas into.")]) -> None:
    """Writes the JSON Schema of every shape in the contract."""
    for path in write_schemas(out):
        typer.echo(path)
