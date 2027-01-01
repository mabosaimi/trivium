from pathlib import Path

import pytest
import yaml

from trivium.profile import load_profile

BASE = {
    "name": "t",
    "audience": {"languages": ["ar"], "wikis": ["ar.wikipedia"]},
    "categories": ["geography", "music", "sport", "food"],
}
POOL = {"layer": "things", "purpose": "known", "size": 10}


def profile_file(tmp_path: Path, **changes) -> Path:
    path = tmp_path / "profile.yaml"
    path.write_text(yaml.safe_dump({**BASE, **changes}, allow_unicode=True), encoding="utf-8")
    return path


def test_loads_the_arabic_reference_profile():
    p = load_profile(Path("profiles/reference-ar.yaml"))
    assert p.audience.wikis == ["ar.wikipedia"] and len(p.audience.home) == 22
    assert (p.fame.months, p.fame.w_affinity, p.fame.w_home) == (12, 0.05, 0.15)
    assert (p.things.keep, p.things.candidates) == (20_000, 60_000)
    assert p.pools["names"].purpose == "known" and p.pools["names"].size == 2000
    assert p.exclusions["adult-items"].items[0] == "Q3100749"


def test_the_english_reference_profile_has_no_home():
    assert load_profile(Path("profiles/reference-en.yaml")).audience.home == []


def test_a_misspelt_key_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="catagories"):
        load_profile(profile_file(tmp_path, catagories=["x"]))


@pytest.mark.parametrize("part", ["languages", "wikis"])
def test_an_audience_needs_a_language_and_a_wiki(tmp_path, part):
    with pytest.raises(ValueError, match=f"audience.{part}"):
        load_profile(profile_file(tmp_path, audience={**BASE["audience"], part: []}))


@pytest.mark.parametrize("wiki", ["ar.wikipedia.org", "example.org/x#", "AR.wikipedia"])
def test_a_wiki_is_named_as_the_dumps_name_it(tmp_path, wiki):
    with pytest.raises(ValueError, match="audience.wikis"):
        load_profile(profile_file(tmp_path, audience={**BASE["audience"], "wikis": [wiki]}))


def test_a_share_is_a_part_of_one_not_a_percentage(tmp_path):
    with pytest.raises(ValueError, match="fame.min_mobile_share"):
        load_profile(profile_file(tmp_path, fame={"min_mobile_share": 5}))


def test_a_layer_not_built_yet_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="questions"):
        load_profile(profile_file(tmp_path, pools={"q": {**POOL, "layer": "questions"}}))


def test_a_pool_category_must_be_in_the_profile(tmp_path):
    with pytest.raises(ValueError, match="opera"):
        load_profile(profile_file(tmp_path, pools={"names": {**POOL, "categories": ["opera"]}}))


def test_minimums_must_fit_in_the_pool(tmp_path):
    with pytest.raises(ValueError, match="names"):
        load_profile(profile_file(tmp_path, pools={"names": {**POOL, "min_per_category": 3}}))


def test_minimums_count_the_pool_s_own_categories(tmp_path):
    pool = {**POOL, "min_per_category": 3, "categories": ["music", "food"]}
    assert load_profile(profile_file(tmp_path, pools={"names": pool})).pools["names"].min_per_category == 3


@pytest.mark.parametrize(
    "condition",
    [
        {"living": True, "keywords": ["x"]},
        {"property": "P106"},
        {"under": ["Q5"]},
        {"property": "P106", "under": ["Q5"], "present": True},
        {"property": "P97", "present": True, "except": ["Q5"]},
        {"any": [{"living": True}], "all": [{"living": True}]},
        {"any": [{"living": True, "keywords": ["x"]}]},
        {},
    ],
)
def test_a_condition_takes_exactly_one_form(tmp_path, condition):
    with pytest.raises(ValueError):
        load_profile(profile_file(tmp_path, exclusions={"x": condition}))


@pytest.mark.parametrize(
    "condition",
    [
        {"property": "P106", "under": ["Q5"]},
        {"property": "P97", "present": True},
        {"living": True},
        {"keywords": ["x"]},
        {"any": [{"living": True}, {"keywords": ["x"]}]},
        {"all": [{"living": True}, {"property": "P39", "under": ["Q116"]}]},
    ],
)
def test_each_form_of_condition_loads(tmp_path, condition):
    p = load_profile(profile_file(tmp_path, exclusions={"x": condition}))
    assert p.exclusions["x"].model_dump(exclude_none=True) == condition
