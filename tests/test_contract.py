import json
from pathlib import Path

import pytest
from helpers import release
from pydantic import ValidationError

from trivium.contract import AnswerRecord, Manifest, write_schemas


def test_the_checked_in_schemas_are_current(tmp_path):
    fresh = {p.name: p.read_text(encoding="utf-8") for p in write_schemas(tmp_path)}
    stored = Path("docs/contract").glob("*.schema.json")
    assert fresh == {p.name: p.read_text(encoding="utf-8") for p in stored}
    assert set(fresh) == {
        "thing.schema.json",
        "pool-item.schema.json",
        "manifest.schema.json",
        "answer-record.schema.json",
    }


def test_the_spec_example_is_a_valid_answer_record():
    AnswerRecord.model_validate(
        {
            "v": 1,
            "item": "q_9f2c",
            "release": 12,
            "session": "7f3a41d0",
            "day": "2026-12-18",
            "asked": 6,
            "answered": 5,
            "correct": 3,
            "shown": ["o_a1", "o_c7", "o_e2"],
            "picks": {"answer": 3, "o_c7": 2},
            "guesses": None,
            "ms": 5400,
            "fun": 2,
            "boring": 0,
            "reports": 0,
            "signals": {"laugh": 3},
        }
    )


def test_a_newer_format_is_not_this_manifest(tmp_path):
    manifest = json.loads((release(tmp_path) / "manifest.json").read_text(encoding="utf-8"))
    with pytest.raises(ValidationError):
        Manifest.model_validate({**manifest, "format": 2})
