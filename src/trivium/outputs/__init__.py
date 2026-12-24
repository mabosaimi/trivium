from collections.abc import Callable
from datetime import datetime
from importlib.metadata import entry_points
from pathlib import Path

from trivium.profile import Profile
from trivium.state import State

# An output form writes the built content into the folder given and returns what it wrote, if anything.
OutputForm = Callable[[State, Profile, Path, datetime], Path | None]


def output_forms() -> dict[str, OutputForm]:
    """Every output form installed: the entry points of the group `trivium.outputs`."""
    return {point.name: point.load() for point in entry_points(group="trivium.outputs")}
