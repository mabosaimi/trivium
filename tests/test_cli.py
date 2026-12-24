from typer.testing import CliRunner

from trivium.cli import app


def test_version():
    assert CliRunner().invoke(app, ["version"]).output.strip() == "trivium 0.1.0"
