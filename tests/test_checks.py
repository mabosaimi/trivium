import pytest
import yaml
from helpers import MUSIC_IDS, good
from typer.testing import CliRunner

from trivium import cli
from trivium.checks import CheckFailure, run_checks, views
from trivium.profile import Condition, PoolDef


def first(**changes):
    """Changes the first thing: Egypt, the best known."""
    return lambda things, pool: things[0].update(changes)


def named(**changes):
    """Changes the first thing's Arabic name or accepted spellings."""
    return lambda things, pool: things[0]["names"]["ar"].update(changes)


def no_music(things, pool):
    pool[:] = [row for row in pool if row[0] not in MUSIC_IDS]


def many_faults(things, pool):
    """Twenty-five more things, each sound but for its fame."""
    things.extend({**things[0], "id": f"wd:Q{number}", "fame": 2.0} for number in range(1000, 1025))


def failed(tmp_path, spoil=None, **profile) -> dict[str, list[tuple]]:
    """The rows of each check that failed, by its name. Keywords change the profile after the state is written."""
    state, settings = good(tmp_path, spoil=spoil)
    return {failure.name: failure.rows for failure in run_checks(state, settings.model_copy(update=profile))}


def names_pool(**changes) -> dict[str, PoolDef]:
    return {"names": PoolDef(**{"layer": "things", "purpose": "known", "size": 4, **changes})}


def test_a_clean_state_passes(tmp_path):
    assert run_checks(*good(tmp_path)) == []


@pytest.mark.parametrize(
    "check, spoil",
    [
        ("unique_ids", lambda things, pool: things.append(dict(things[0]))),
        ("id_shape", lambda things, pool: things[0].update(id="Q42")),
        ("names_present", lambda things, pool: things[0]["names"]["ar"].update(name="  ")),
        ("name_sane", lambda things, pool: things[0]["names"]["ar"].update(name="x" * 81)),
        ("category_listed", lambda things, pool: things[0].update(category="opera")),
        ("fame_range", lambda things, pool: things[0].update(fame=1.2)),
        ("regions_iso", lambda things, pool: things[0].update(regions=["Saudi"])),
        ("banned_words", lambda things, pool: things[0]["names"]["ar"].update(accept=["كلب جنس"])),
        ("pool_shape", lambda things, pool: pool.append(("wd:Q404", 0.1))),
        ("pool_minimums", lambda things, pool: [pool.remove(x) for x in list(pool) if x[0] in MUSIC_IDS]),
    ],
)
def test_each_check_catches_its_fault(check, spoil, tmp_path):
    assert check in [f.name for f in run_checks(*good(tmp_path, spoil=spoil))]


def test_a_failure_carries_the_offending_rows(tmp_path):
    [f] = run_checks(*good(tmp_path, spoil=lambda things, pool: things[0].update(fame=1.2)))
    assert f.name == "fame_range" and len(f.rows) == 1


# The faults a check written the easy way lets through: a missing value, a near miss, a folded spelling.
@pytest.mark.parametrize(
    "spoil, check, rows",
    [
        (first(id=None), "id_shape", [(None,)]),
        (first(id="wd:Q79 "), "id_shape", [("wd:Q79 ",)]),
        (lambda things, pool: things[0]["names"].update(ar=None), "names_present", [("wd:Q79",)]),
        (named(name="مصر\tالعربية"), "name_sane", [("wd:Q79", "ar", "مصر\tالعربية")]),
        (named(name="مصر\nالعربية"), "name_sane", [("wd:Q79", "ar", "مصر\nالعربية")]),
        (first(category=None), "category_listed", [("wd:Q79", None)]),
        (first(fame=None), "fame_range", [("wd:Q79", None)]),
        (first(fame=0), "fame_range", [("wd:Q79", 0.0)]),
        (first(regions=["EG", "sa", "SAU"]), "regions_iso", [("wd:Q79", "SAU"), ("wd:Q79", "sa")]),
        (named(name="الجِنس الآخر"), "banned_words", [("wd:Q79", "الجِنس الآخر", "الجنس")]),
        (
            lambda things, pool: pool.__setitem__(1, ("wd:Q404", 0.75)),
            "pool_shape",
            [("names", "not a thing", "wd:Q404")],
        ),
        (lambda things, pool: pool.append(pool[0]), "pool_shape", [("names", "over its size", "5 of 4")]),
        (lambda things, pool: pool.clear(), "pool_shape", [("names", "empty", None)]),
    ],
)
def test_a_fault_shows_in_its_check_s_rows(spoil, check, rows, tmp_path):
    assert failed(tmp_path, spoil)[check] == rows


@pytest.mark.parametrize(
    "spoil",
    [
        named(name="x" * 80),
        first(regions=[]),
        # "nationality" only holds a banned word inside it.
        named(accept=["الجنسية المصرية"]),
    ],
)
def test_what_is_sound_passes(spoil, tmp_path):
    assert failed(tmp_path, spoil) == {}


def test_a_name_in_a_language_the_profile_does_not_list_is_no_name(tmp_path):
    def english_only(things, pool):
        things[0]["names"] = {"ar": None, "en": {"name": "Egypt", "accept": []}}

    assert failed(tmp_path, english_only) == {"names_present": [("wd:Q79",)]}


def test_a_keyword_of_two_words_bans_a_text_that_holds_both(tmp_path):
    # Two rules share the keyword: it still counts as one.
    shared = Condition(keywords=["Sex Tape"])
    rules = {"exclude": ["one", "two"], "exclusions": {"one": shared, "two": shared}}
    assert failed(tmp_path, named(accept=["A tape of sex"]), **rules) == {
        "banned_words": [("wd:Q79", "A tape of sex", "Sex Tape")]
    }
    assert failed(tmp_path / "b", named(accept=["Tape"]), **rules) == {}
    assert failed(tmp_path / "c", named(name="Sex", accept=["Tape"]), **rules) == {}


def test_a_keyword_is_banned_under_any_and_not_as_one_part_of_all(tmp_path):
    parts = [Condition(keywords=["مصر"]), Condition(property="P31", under=["Q5"])]
    assert failed(tmp_path, exclude=["either"], exclusions={"either": Condition(any=parts)}) == {
        "banned_words": [("wd:Q79", "جمهوريّة مصر العربيّة", "مصر"), ("wd:Q79", "مصر", "مصر")]
    }
    assert failed(tmp_path / "b", exclude=["both"], exclusions={"both": Condition(all=parts)}) == {}


def test_an_item_a_rule_allows_may_hold_its_keyword(tmp_path):
    banned = [("wd:Q79", "جمهوريّة مصر العربيّة", "مصر"), ("wd:Q79", "مصر", "مصر")]
    word = Condition(keywords=["مصر"])
    allowing = Condition(keywords=["مصر"], allow=["Q79"])
    assert failed(tmp_path, exclude=["one"], exclusions={"one": word}) == {"banned_words": banned}
    assert failed(tmp_path / "b", exclude=["one"], exclusions={"one": allowing}) == {}
    outer = Condition(any=[word], allow=["Q79"])
    assert failed(tmp_path / "c", exclude=["one"], exclusions={"one": outer}) == {}
    # A second rule that bans the word and allows nothing would have taken the item.
    both = {"exclude": ["one", "two"], "exclusions": {"one": allowing, "two": word}}
    assert failed(tmp_path / "d", **both) == {"banned_words": banned}


def test_a_pool_that_was_never_filled_is_empty(tmp_path):
    state, profile = good(tmp_path)
    state.path("pools/names").unlink()
    assert [(f.name, f.rows) for f in run_checks(state, profile)] == [
        ("pool_minimums", [("names", "geography", 0, 1), ("names", "music", 0, 1)]),
        ("pool_shape", [("names", "empty", None)]),
    ]


def test_a_pool_owes_its_minimum_only_to_the_categories_it_names(tmp_path):
    assert failed(tmp_path, no_music, pools=names_pool(categories=["geography"], min_per_category=1)) == {}


def test_a_category_short_of_a_minimum_of_two_is_reported(tmp_path):
    def one_city_less(things, pool):
        del pool[1]

    assert failed(tmp_path, one_city_less, pools=names_pool(min_per_category=2)) == {
        "pool_minimums": [("names", "geography", 1, 2)]
    }


def test_a_profile_with_no_pools_passes(tmp_path):
    assert failed(tmp_path, pools={}) == {}


def test_only_the_first_twenty_rows_are_kept(tmp_path):
    assert failed(tmp_path, many_faults) == {"fame_range": [(f"wd:Q{n}", 2.0) for n in range(1000, 1020)]}


def test_checks_can_run_again_on_the_same_state(tmp_path):
    state, profile = good(tmp_path, first(fame=1.2))
    assert run_checks(state, profile) == [CheckFailure("fame_range", [("wd:Q79", 1.2)])]
    assert run_checks(state, profile) == [CheckFailure("fame_range", [("wd:Q79", 1.2)])]


def test_a_layer_with_no_checks_is_an_error_not_a_pass(tmp_path):
    with pytest.raises(LookupError, match="^no checks for the layer: questions$"):
        run_checks(*good(tmp_path), layer="questions")


def test_a_pool_s_language_is_its_own_or_the_profile_s_first(tmp_path):
    state, profile = good(tmp_path)
    pools = {**names_pool(), "english": PoolDef(layer="things", purpose="known", size=9, lang="en")}
    con = views(state, profile.model_copy(update={"pools": pools}))
    assert con.execute("select * from pool_defs order by all").fetchall() == [
        ("english", 9, 0, "en"),
        ("names", 4, 0, "ar"),
    ]


def run_check(tmp_path, spoil=None, **changes):
    state, profile = good(tmp_path, spoil=spoil)
    settings = {**profile.model_dump(mode="json", exclude_none=True), **changes}
    path = tmp_path / "profile.yaml"
    path.write_text(yaml.safe_dump(settings, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return CliRunner().invoke(cli.app, ["check", "--profile", str(path), "--state", str(state.root)])


def test_the_command_exits_1_and_names_the_check(tmp_path):
    result = run_check(tmp_path, first(fame=1.2, category="opera"))
    assert result.exit_code == 1
    assert result.output.splitlines() == [
        "category_listed:",
        "  ('wd:Q79', 'opera')",
        "fame_range:",
        "  ('wd:Q79', 1.2)",
    ]


def test_the_command_says_ok_on_a_clean_state(tmp_path):
    result = run_check(tmp_path)
    assert result.exit_code == 0 and result.output.splitlines() == ["checks ok"]


def test_the_command_says_when_it_shows_only_the_first_rows(tmp_path):
    lines = run_check(tmp_path, many_faults).output.splitlines()
    assert len(lines) == 22 and lines[21] == "  and maybe more: these are the first 20 rows"


def test_the_command_says_when_no_things_are_stored(tmp_path):
    state, _ = good(tmp_path)
    state.path("things").unlink()
    result = CliRunner().invoke(
        cli.app, ["check", "--profile", "profiles/reference-ar.yaml", "--state", str(state.root)]
    )
    assert result.exit_code == 1
    assert result.output.splitlines() == ["check failed: the state holds no things table"]


def test_the_command_refuses_a_rule_nobody_defined(tmp_path):
    result = run_check(tmp_path, exclude=["adult", "nope"])
    assert result.exit_code == 2 and "no exclusion rule named: nope" in result.output
