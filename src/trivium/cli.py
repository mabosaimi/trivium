import typer

from trivium import __version__

app = typer.Typer(no_args_is_help=True)


@app.callback()
def main() -> None:
    """Builds what an audience knows from open data."""


@app.command()
def version() -> None:
    typer.echo(f"trivium {__version__}")
