import re
from pathlib import Path

import pytest
import yaml
from helpers import NONE, REFS, SOME, facts

from trivium.profile import Condition, load_profile
from trivium.things.screening import Signals, excluded_by, load_rules, matches, rule_properties, words

REFERENCE = Path("profiles/reference-ar.yaml")
AR = load_profile(REFERENCE)
OFFICIALS = Condition(
    all=[
        Condition(living=True),
        Condition(
            any=[
                Condition(property="P106", under=["Q82955", "Q116", "Q2478141"]),
                Condition(property="P39", under=["Q82955", "Q116", "Q2478141"]),
                Condition(property="P97", present=True),
                Condition(property="P53", under=["Q2006518"]),
            ]
        ),
    ]
)
WEBCAM_MODEL = facts(P31=["Q5"], P106=["Q17125263", "Q1027930"])


def out(thing, *texts, profile=AR):
    return excluded_by(thing, texts, load_rules(profile), REFS)


def custom(tmp_path, **changes):
    """The reference profile with some keys replaced."""
    path = tmp_path / "profile.yaml"
    base = yaml.safe_load(REFERENCE.read_text(encoding="utf-8"))
    path.write_text(yaml.safe_dump({**base, **changes}, allow_unicode=True), encoding="utf-8")
    return load_profile(path)


def test_adult_by_occupation_subclass():
    # A YouTuber who is also a webcam model.
    assert out(WEBCAM_MODEL) == "adult"


def test_adult_by_genre():
    assert out(facts(P31=["Q11424"], P136=["Q185529"])) == "adult"


def test_adult_by_what_it_is():
    assert out(facts(P31=["Q185529"])) == "adult"


def test_adult_by_industry():
    # A company whose other facts say only "business".
    assert out(facts(P31=["Q4830453"], P452=["Q4373046"])) == "adult"


def test_an_actor_is_not_adult():
    assert out(facts(P31=["Q5"], P106=["Q10800557"])) is None


def test_an_exception_takes_the_values_nearer_to_it():
    # Wikidata files the erotic photography model under sex worker.
    rule = Condition(property="P106", under=["Q852857"], **{"except": ["Q3286043"]})
    assert not matches(rule, facts(P31=["Q5"], P106=["Q3286043"]), [], REFS)
    # A webcam model is as near to the rule as to its exception, and the rule keeps it.
    assert matches(rule, facts(P31=["Q5"], P106=["Q1027930"]), [], REFS)


def test_erotica_is_a_rule_of_its_own(tmp_path):
    only_adult = custom(tmp_path, exclude=["adult"])
    film, book = facts(P31=["Q11424"], P136=["Q599558"]), facts(P31=["Q7725634"], P136=["Q747483"])
    for soft in (facts(P31=["Q5"], P106=["Q33999", "Q3286043"]), film, book):
        assert out(soft) == "erotica" and out(soft, profile=only_adult) is None


def test_a_deprecated_value_excludes_nothing():
    assert out(facts(P31=["Q5"], P106=["Q33999"], deprecated={"P106": ["Q488111"]})) is None


def test_a_rule_reads_the_claims_under_the_preferred_one_too():
    # The rank says which job is the main one. The other was still held.
    assert out(facts(P31=["Q5"], P106=["Q488111"], preferred={"P106": ["Q33999"]})) == "adult"


def test_keyword_is_a_whole_word():
    assert out(facts(), "كلب", "كلب (جنس)") == "adult-words"
    assert out(facts(), "سكس بستلس") == "adult-words"
    assert out(facts(), "الجنسية السعودية") is None
    assert (
        words("Sex Pistols") == {"sex", "pistols"}
        and "sex" not in words("Essex")
        and words("جِنـس") == {"جنس"}
    )
    assert words("كلب_(جنس)") == {"كلب", "جنس"}


def test_arabic_letter_variants_are_one_spelling():
    assert words("أفلام إباحية آلة جنسى") == words("افلام اباحيه اله جنسي")
    assert out(facts(), "افلام اباحية") == "adult-words"


def test_words_fold_width_ligatures_and_keep_digits():
    assert words("ＸＸＸ 7up ﬁlm-2024") == {"xxx", "7up", "film", "2024"}
    assert words("ﻻ") == {"لا"} and words(" (،) ") == set()


def test_a_keyword_is_folded_like_the_text():
    rule = Condition(keywords=["XXX", "جِنس"])
    assert matches(rule, facts(), ["Triple xxx"], REFS) and matches(rule, facts(), ["كلب (جنس)"], REFS)
    assert not matches(rule, facts(), ["sex", "xxxx"], REFS)


def test_a_keyword_of_several_words_needs_them_all_in_one_text():
    rule = Condition(keywords=["sex tape"])
    assert matches(rule, facts(), ["The Sex Tape (film)"], REFS)
    assert not matches(rule, facts(), ["tape measure", "sex"], REFS)


def test_a_keyword_with_no_word_in_it_matches_nothing():
    assert not matches(Condition(keywords=["", "--"]), facts(), ["a - b", ""], REFS)


def speaking(tmp_path, languages, rule):
    audience = {**AR.audience.model_dump(), "languages": languages}
    return custom(tmp_path, audience=audience, exclude=["words"], exclusions={"words": rule})


def test_keywords_by_language_are_those_of_the_profiles_languages(tmp_path):
    rule = {"keywords": {"ar": ["سكس"], "en": ["porno"]}}
    arabic, both = speaking(tmp_path, ["ar"], rule), speaking(tmp_path, ["ar", "en"], rule)
    assert out(facts(), "سكس", profile=arabic) == "words" and out(facts(), "Porno", profile=arabic) is None
    assert out(facts(), "Porno", profile=both) == "words"


def test_keywords_by_language_need_a_list_for_each_language(tmp_path):
    # Without one the names in that language would go unread, and nothing would say so.
    nested = {"any": [{"keywords": {"ar": ["سكس"]}}]}
    with pytest.raises(ValueError, match="words.*fr"):
        load_rules(speaking(tmp_path, ["ar", "fr"], nested))


def test_keywords_by_language_are_not_matched_as_they_stand():
    # The language codes would be taken for the keywords.
    with pytest.raises(TypeError):
        matches(Condition(keywords={"ar": ["سكس"]}), facts(), ["ar"], REFS)


def test_a_living_office_holder():
    assert matches(OFFICIALS, facts(P31=["Q5"], P106=["Q43845"], P39=["Q1476165"]), [], REFS)


def test_a_living_prince_by_office():
    assert matches(OFFICIALS, facts(P31=["Q5"], P39=["Q12251224"]), [], REFS)


def test_a_royal_by_family():
    assert matches(OFFICIALS, facts(P31=["Q5"], P53=["Q31711"]), [], REFS)


def test_a_title_held_is_enough():
    assert matches(OFFICIALS, facts(P31=["Q5"], P97=[SOME]), [], REFS)
    assert not matches(OFFICIALS, facts(P31=["Q5"], P97=[NONE]), [], REFS)


def test_a_goodwill_ambassador_is_not_an_official():
    assert not matches(OFFICIALS, facts(P31=["Q5"], P106=["Q10800557"], P39=["Q3346582"]), [], REFS)


def test_the_dead_are_not_living():
    dead = facts(P31=["Q5"], P106=["Q82955"], P570=[SOME])
    assert not matches(OFFICIALS, dead, [], REFS)
    assert not matches(Condition(living=True), facts(P31=["Q515"]), [], REFS)


def test_living_false_is_a_person_who_died():
    died = Condition(living=False)
    assert matches(died, facts(P31=["Q5"], P570=[SOME]), [], REFS)
    assert not matches(died, facts(P31=["Q5"]), [], REFS) and not matches(died, facts(P31=["Q515"]), [], REFS)


def test_present_false_is_a_thing_without_the_property():
    untitled = Condition(property="P97", present=False)
    assert matches(untitled, facts(P31=["Q5"]), [], REFS)
    assert not matches(untitled, facts(P31=["Q5"], P97=["Q1"]), [], REFS)


def test_all_needs_every_part_and_any_needs_one():
    human, royal = Condition(property="P31", under=["Q5"]), Condition(property="P53", present=True)
    prince = facts(P31=["Q5"], P53=["Q31711"])
    assert matches(Condition(all=[human, royal]), prince, [], REFS)
    assert not matches(Condition(all=[human, royal]), facts(P31=["Q5"]), [], REFS)
    assert matches(Condition(any=[royal, human]), facts(P31=["Q5"]), [], REFS)
    assert not matches(Condition(any=[royal, human]), facts(P31=["Q515"]), [], REFS)


def test_rule_properties_lists_what_rules_read():
    assert rule_properties({"o": OFFICIALS}) == {"P106", "P39", "P97", "P53"}
    assert rule_properties(load_rules(AR)) == {"P106", "P136", "P31", "P452"}


def test_the_first_matching_rule_is_named(tmp_path):
    assert out(WEBCAM_MODEL, "سكس") == "adult"
    assert (
        out(WEBCAM_MODEL, "سكس", profile=custom(tmp_path, exclude=["adult-words", "adult"])) == "adult-words"
    )


def test_texts_are_read_once_for_every_rule(tmp_path):
    rules = {"first": {"keywords": ["zzz"]}, "second": {"keywords": ["سكس"]}}
    profile = custom(tmp_path, exclude=["first", "second"], exclusions=rules)
    assert excluded_by(facts(), iter(["سكس"]), load_rules(profile), REFS) == "second"
    either = Condition(any=[Condition(keywords=["a"]), Condition(keywords=["b"])])
    assert matches(either, facts(), iter(["b"]), REFS)


def test_only_the_rules_a_profile_names_apply(tmp_path):
    assert out(WEBCAM_MODEL, "سكس", profile=custom(tmp_path, exclude=[])) is None
    assert list(load_rules(AR)) == ["adult", "erotica", "adult-words", "adult-items", "search-bait"]


def test_a_rule_can_name_items():
    rule = Condition(items=["Q3100749"])
    assert matches(rule, facts(qid="Q3100749"), [], REFS) and not matches(rule, facts(qid="Q31007"), [], REFS)


def test_a_rule_can_read_the_share_from_phones_and_home():
    # A foreign thing read almost only on phones is read for its name. One of the audience's own is not.
    bait = Condition(all=[Condition(min_mobile_share=0.97), Condition(home=False)])
    assert matches(bait, facts(), [], REFS, Signals(mobile=0.97, home=False))
    assert not matches(bait, facts(), [], REFS, Signals(mobile=0.969, home=False))
    assert not matches(bait, facts(), [], REFS, Signals(mobile=0.99, home=True))


def test_a_rule_lets_through_the_items_it_allows():
    bowl, film = facts(qid="Q1065229"), facts(qid="Q25136249")
    rule = Condition(keywords=["xxx"], allow=["Q1065229"])
    assert not matches(rule, bowl, ["Super Bowl XXX"], REFS) and matches(rule, film, ["XXX"], REFS)
    # The allowance is the condition's own: another one still takes the item.
    other = Condition(keywords=["bowl"])
    assert matches(Condition(any=[rule, other]), bowl, ["Super Bowl XXX"], REFS)
    assert not matches(Condition(any=[rule, other], allow=["Q1065229"]), bowl, ["Super Bowl XXX"], REFS)


def test_what_the_first_real_build_let_through():
    # An obscene word in a book's title, and an adult channel whose facts say only "specialty channel".
    assert out(facts(), "نواضر الأيك في معرفة النيك") == "adult-words"
    assert out(facts(qid="Q3100749", P31=["Q561068"]), "إكس إكس إل") == "adult-items"
    assert out(facts(), "نيك جوناس") is None
    # A coarse word behind "and" in a film's title. An empire whose name only starts like a listed word stays.
    assert out(facts(), "الأم والعاهرة") == "adult-words" and out(facts(), "إمبراطورية كانيم-بورنو") is None


def test_an_unknown_rule_name_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="nope"):
        load_rules(custom(tmp_path, exclude=["adult", "nope"]))


def test_a_profile_rule_can_replace_a_built_in_one(tmp_path):
    profile = custom(tmp_path, exclude=["adult"], exclusions={"adult": {"keywords": ["x"]}})
    assert out(WEBCAM_MODEL, profile=profile) is None and out(facts(), "x y", profile=profile) == "adult"


def test_the_built_in_rules_are_well_formed():
    def leaves(cond):
        parts = (cond.any or []) + (cond.all or [])
        return [leaf for part in parts for leaf in leaves(part)] if parts else [cond]

    rules = load_rules(AR)
    for leaf in leaves(rules["adult"]) + leaves(rules["erotica"]):
        assert re.fullmatch("P[0-9]+", leaf.property) and leaf.under, leaf
        assert all(re.fullmatch("Q[0-9]+", qid) for qid in [*leaf.under, *(leaf.except_ or [])]), leaf
