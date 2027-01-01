import sys
from pathlib import Path

import pytest

FAKE = Path(__file__).with_name("fake_hub.py")


@pytest.fixture
def hub(tmp_path) -> Path:
    """Where the fake hosts keep what they are sent, with `gh` and `hf` in its `bin`."""
    hub = tmp_path / "hub"
    (hub / "bin").mkdir(parents=True)
    for name in ("gh", "hf"):
        script = hub / "bin" / name
        script.write_text(f'#!/bin/sh\nexec "{sys.executable}" -S "{FAKE}" {name} "$@"\n')
        script.chmod(0o755)
    return hub
