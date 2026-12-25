import pytest
from typer.testing import CliRunner

from trivium.cli import app


def test_version():
    assert CliRunner().invoke(app, ["version"]).output.strip() == "trivium 0.1.0"


SOUND = "name: x\naudience: {languages: [ar], wikis: [ar.wikipedia]}\ncategories: [music]\n"
NO_WIKI = SOUND.replace("[ar.wikipedia]", "[]")
TIGHT_POOL = SOUND + "pools: {names: {layer: things, purpose: known, size: 1, min_per_category: 2}}\n"
MISSPELT_KIND = SOUND + "mapping: {singr: music}\n"


@pytest.mark.parametrize(
    "text, said",
    [
        (None, "profile.yaml"),
        ("name: [unclosed", "profile.yaml"),
        (NO_WIKI, "audience.wikis"),
        (TIGHT_POOL, "1 categories at 2 each do not fit in 1"),
        (MISSPELT_KIND, "singr"),
    ],
)
def test_a_profile_that_cannot_be_read_is_a_usage_error(text, said, tmp_path):
    path = tmp_path / "profile.yaml"
    if text is not None:
        path.write_text(text, encoding="utf-8")
    # The pretty error box wraps long lines, so the width is fixed wide.
    result = CliRunner().invoke(
        app, ["check", "--profile", str(path), "--state", str(tmp_path)], terminal_width=300
    )
    assert result.exit_code == 2 and said in result.output and "Traceback" not in result.output
