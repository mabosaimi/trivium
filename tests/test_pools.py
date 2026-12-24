import pytest
import yaml
from helpers import city, facts, page, reference, seed
from typer.testing import CliRunner

from trivium import cli
from trivium.pools import build_pools, fill_pool, load_purposes
from trivium.profile import PoolDef, Profile, Purpose
from trivium.things.build import build_things, candidates

MONTHS = ["2026-09", "2026-10", "2026-11"]


def t(id, category, fame, lang="ar"):
    return {"id": id, "category": category, "fame": fame, "names": {lang: {"name": id, "accept": []}}}


THINGS = [
    t("wd:Q1", "geography", 1.0),
    t("wd:Q2", "geography", 0.9),
    t("wd:Q3", "geography", 0.8),
    t("wd:Q4", "music", 0.3),
    t("wd:Q5", "music", 0.2),
    t("wd:Q6", "football", 0.1, lang="en"),
]
KNOWN = Purpose(weights={"fame": 1.0})


def pool(**kw):
    return PoolDef(layer="things", purpose="known", **kw)


def ids(result):
    return [i for i, _ in result]


def test_known_takes_the_most_famous():
    assert fill_pool(THINGS, pool(size=3), KNOWN, "ar") == [("wd:Q1", 1.0), ("wd:Q2", 0.9), ("wd:Q3", 0.8)]


def test_a_minimum_swaps_in_from_the_bottom():
    both = pool(size=3, min_per_category=1, categories=["geography", "music"])
    assert ids(fill_pool(THINGS, both, KNOWN, "ar")) == ["wd:Q1", "wd:Q2", "wd:Q4"]


def test_a_category_filter():
    assert ids(fill_pool(THINGS, pool(size=5, categories=["music"]), KNOWN, "ar")) == ["wd:Q4", "wd:Q5"]


def test_an_item_needs_a_name_in_the_pool_language():
    assert "wd:Q6" not in ids(fill_pool(THINGS, pool(size=9), KNOWN, "ar"))
    assert dict(fill_pool(THINGS, pool(size=9, lang="en"), KNOWN, "ar")) == {"wd:Q6": 0.1}


def test_a_short_category_gives_what_it_has():
    both = pool(size=6, min_per_category=3, categories=["geography", "music"])
    assert ids(fill_pool(THINGS, both, KNOWN, "ar")) == ["wd:Q1", "wd:Q2", "wd:Q3", "wd:Q4", "wd:Q5"]


def test_no_things_fill_no_pool():
    assert fill_pool([], pool(size=3, min_per_category=1), KNOWN, "ar") == []


def test_ties_break_by_id():
    tied = [t("wd:Q9", "music", 0.5), t("wd:Q11", "music", 0.5), t("wd:Q10", "music", 0.5)]
    assert ids(fill_pool(tied, pool(size=2), KNOWN, "ar")) == ["wd:Q10", "wd:Q11"]


def test_a_profile_purpose_blends_scores():
    assert fill_pool(THINGS, pool(size=2), Purpose(weights={"fame": 2.0}), "ar") == [
        ("wd:Q1", 2.0),
        ("wd:Q2", 1.8),
    ]
    odd = [{**t("wd:Q1", "music", 0.9), "fun": 0.1}, {**t("wd:Q2", "music", 0.5), "fun": 0.4}]
    blend = Purpose(weights={"fame": 1.0, "fun": 2.0})
    assert fill_pool(odd, pool(size=2), blend, "ar") == [("wd:Q2", 1.3), ("wd:Q1", 1.1)]


def test_weights_are_rounded_to_six_places():
    assert fill_pool([t("wd:Q1", "music", 1 / 3)], pool(size=1), KNOWN, "ar") == [("wd:Q1", 0.333333)]


def test_a_score_the_things_do_not_carry_is_an_error():
    with pytest.raises(ValueError, match="surprise"):
        fill_pool(THINGS, pool(size=3), Purpose(weights={"surprise": 1.0}), "ar")


def test_a_name_left_empty_is_no_name():
    nameless = {**t("wd:Q7", "music", 0.99), "names": {"ar": None, "en": {"name": "Seven", "accept": []}}}
    assert ids(fill_pool([nameless, *THINGS], pool(size=1), KNOWN, "ar")) == ["wd:Q1"]


MIXED = [
    t("wd:Q1", "geography", 1.0),
    t("wd:Q2", "geography", 0.9),
    t("wd:Q3", "geography", 0.8),
    t("wd:Q4", "music", 0.7),
    t("wd:Q5", "music", 0.3),
    t("wd:Q6", "football", 0.2),
    t("wd:Q7", "football", 0.1),
]


def test_the_item_that_makes_room_comes_from_a_category_with_some_to_spare():
    # Music holds exactly its one, so the lightest geography item goes, though a music item is lighter.
    assert ids(fill_pool(MIXED, pool(size=4, min_per_category=1), KNOWN, "ar")) == [
        "wd:Q1",
        "wd:Q2",
        "wd:Q4",
        "wd:Q6",
    ]


def test_two_short_categories_are_both_filled():
    assert ids(fill_pool(MIXED, pool(size=3, min_per_category=1), KNOWN, "ar")) == ["wd:Q1", "wd:Q4", "wd:Q6"]


def test_a_minimum_of_two_takes_the_two_heaviest_of_each():
    assert ids(fill_pool(MIXED, pool(size=6, min_per_category=2), KNOWN, "ar")) == [
        "wd:Q1",
        "wd:Q2",
        "wd:Q4",
        "wd:Q5",
        "wd:Q6",
        "wd:Q7",
    ]


def test_with_no_categories_named_every_category_gets_its_minimum():
    assert ids(fill_pool(THINGS, pool(size=3, min_per_category=1), KNOWN, "ar")) == [
        "wd:Q1",
        "wd:Q2",
        "wd:Q4",
    ]


def profile(**over):
    return Profile.model_validate(reference(**over))


def built(tmp_path, settings):
    """A state holding four things: three cities, most read first, and a politician."""
    official = facts("Q14", P31=["Q5"], P106=["Q82955"])
    pages = [city(11, [40] * 3), city(12, [30] * 3), city(13, [20] * 3), page(14, [10] * 3, facts=official)]
    state = seed(tmp_path, pages)
    candidates(state, settings, MONTHS)
    build_things(state, settings, MONTHS)
    return state


def stored(state, name):
    return state.con.sql(f"select item, weight from {state.table(f'pools/{name}')}").fetchall()


POOLS = {
    "names": {"layer": "things", "purpose": "known", "size": 3},
    "mixed": {
        "layer": "things",
        "purpose": "known",
        "size": 2,
        "min_per_category": 1,
        "categories": ["geography", "politics"],
    },
}


def test_the_built_in_purpose_is_known_by_fame():
    assert load_purposes(profile()) == {"known": KNOWN}


def test_a_profile_s_purpose_joins_or_replaces_the_built_in():
    own = {"known": {"weights": {"fame": 3.0}}, "loved": {"weights": {"fame": 0.5}}}
    purposes = load_purposes(profile(purposes=own))
    assert purposes["known"].weights == {"fame": 3.0} and purposes["loved"].weights == {"fame": 0.5}


def test_build_pools_writes_one_table_per_pool(tmp_path):
    settings = profile(pools=POOLS)
    s = built(tmp_path, settings)
    assert build_pools(s, settings) == {"names": 3, "mixed": 2}
    assert stored(s, "names") == [("wd:Q11", 1.0), ("wd:Q12", 0.75), ("wd:Q13", 0.5)]
    assert stored(s, "mixed") == [("wd:Q11", 1.0), ("wd:Q14", 0.25)]


def test_a_pool_reads_names_in_the_profile_s_first_language(tmp_path):
    settings = profile(pools=POOLS, languages=["en", "ar"])
    s = built(tmp_path, settings)
    assert build_pools(s, settings) == {"names": 0, "mixed": 0}
    arabic = {"names": {**POOLS["names"], "lang": "ar"}}
    assert build_pools(s, profile(pools=arabic, languages=["en", "ar"])) == {"names": 3}


def test_an_unknown_purpose_is_an_error(tmp_path):
    settings = profile(pools={"names": {"layer": "things", "purpose": "nope", "size": 5}})
    s = built(tmp_path, settings)
    with pytest.raises(ValueError, match="nope"):
        build_pools(s, settings)
    assert not s.exists("pools/names")


def test_a_pool_nothing_fits_is_stored_empty(tmp_path):
    music = {"names": {"layer": "things", "purpose": "known", "size": 3, "categories": ["music"]}}
    s = built(tmp_path, profile())
    assert build_pools(s, profile(pools=music)) == {"names": 0} and stored(s, "names") == []


def run_pools(tmp_path, settings):
    built(tmp_path, Profile.model_validate(settings))
    path = tmp_path / "profile.yaml"
    path.write_text(yaml.safe_dump(settings, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return CliRunner().invoke(cli.app, ["pools", "--profile", str(path), "--state", str(tmp_path / "state")])


def test_the_pools_command_refuses_a_purpose_nobody_defined(tmp_path):
    result = run_pools(
        tmp_path, reference(pools={"names": {"layer": "things", "purpose": "nope", "size": 5}})
    )
    assert result.exit_code == 2 and "no purpose named: nope" in result.output


def test_the_pools_command_refuses_a_score_the_things_lack(tmp_path):
    result = run_pools(tmp_path, reference(pools=POOLS, purposes={"known": {"weights": {"surprise": 1.0}}}))
    assert result.exit_code == 2 and "surprise" in result.output


def test_the_pools_command_prints_what_it_filled(tmp_path):
    result = run_pools(tmp_path, reference(pools=POOLS))
    assert result.exit_code == 0 and "pools: names 3, mixed 2" in result.output.splitlines()


def test_the_pools_command_says_when_no_things_are_stored(tmp_path):
    path = tmp_path / "profile.yaml"
    path.write_text(yaml.safe_dump(reference(pools=POOLS), allow_unicode=True), encoding="utf-8")
    result = CliRunner().invoke(
        cli.app, ["pools", "--profile", str(path), "--state", str(tmp_path / "state")]
    )
    assert result.exit_code == 1
    assert result.output.splitlines() == ["pools failed: the state holds no things table"]
