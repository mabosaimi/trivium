import re
from pathlib import Path

import yaml
from helpers import NONE, REF_ROWS, REFS, SOME, facts

from trivium.profile import load_profile
from trivium.things.facts import Refs, ThingFacts
from trivium.things.kinds import Dropped, Kept, classify, load_kinds

REFERENCE = Path("profiles/reference-ar.yaml")
EN = ["en"]
MECCA = ["Q116291701", "Q692581", "Q486972"]


def kind(thing, profile=None, refs=REFS, languages=None):
    p = profile or load_profile(REFERENCE)
    rows, internal = load_kinds(p)
    return classify(thing, rows, internal, refs, p.categories, languages or p.audience.languages)


def person(*jobs, said="", posts=(), lang="en"):
    """A person by occupations, positions held and one description."""
    return facts(P31=["Q5"], P106=list(jobs), P39=list(posts), descriptions={lang: said})


def custom(tmp_path, **changes):
    """The reference profile with some keys replaced."""
    path = tmp_path / "profile.yaml"
    base = yaml.safe_load(REFERENCE.read_text(encoding="utf-8"))
    path.write_text(yaml.safe_dump({**base, **changes}, allow_unicode=True), encoding="utf-8")
    return load_profile(path)


def test_a_city_through_a_subclass():
    assert kind(facts(P31=["Q110571169"])) == Kept("city", "geography")


def test_mecca_is_a_city():
    assert kind(facts(P31=MECCA)) == Kept("city", "geography")


def test_the_nearest_class_beats_table_order():
    # Television series is two steps up and earlier in the table.
    assert kind(facts(P31=["Q63952888"])) == Kept("anime", "anime-games")


def test_a_football_club_is_not_a_sports_team():
    assert kind(facts(P31=["Q476028"])) == Kept("football-club", "football")


def test_a_season_goes_with_what_it_is_a_season_of():
    # To Wikidata a season is a sports season and nothing of football: its league says which sport.
    assert kind(facts(P31=["Q27020041"], P3450=["Q255633"])) == Kept("football-competition", "football")
    # The league makes the kind finer, never another. MotoGP is a sports discipline too, and its season no sport.
    assert kind(facts(P31=["Q27020041"], P3450=["Q10858737"])) == Kept("sports-competition", "sport")
    # A thing with no kind of its own takes the league's.
    assert kind(facts(P3450=["Q255633"])) == Kept("football-competition", "football")


def test_a_person_by_occupation_in_table_order():
    assert kind(facts(P31=["Q5"], P106=["Q4610556", "Q33999", "Q937857"])) == Kept("footballer", "football")


def test_politics_before_entertainment():
    assert kind(facts(P31=["Q5"], P106=["Q33999", "Q82955"])) == Kept("politician", "politics")
    # However many acting occupations: the group's count never beats an earlier row outside it.
    assert kind(facts(P31=["Q5"], P106=["Q33999", "Q10800557", "Q82955"])) == Kept("politician", "politics")


def test_rows_in_a_group_go_by_the_most_occupations():
    # An actor who also sang is an actor, though musician is the earlier row.
    assert kind(facts(P31=["Q5"], P106=["Q177220", "Q33999", "Q10800557"])) == Kept("actor", "film-tv")
    assert kind(facts(P31=["Q5"], P106=["Q177220", "Q33999"])) == Kept("musician", "music")


def test_an_occupation_counts_for_the_row_nearest_to_it():
    # A business oligarch is an oligarch, and so a ruler, two steps up. The businessperson row names it.
    assert kind(facts(P31=["Q5"], P106=["Q2006045"])) == Kept("businessperson", "tech-business")


def test_an_occupation_as_near_to_two_rows_counts_for_both():
    # A military physician is one step from each row. Counted for the earlier one alone, the two rows would tie.
    assert kind(facts(P31=["Q5"], P106=["Q4002666", "Q39631"])) == Kept("scientist", "science")


def test_a_row_leaves_out_what_is_nearer_to_its_exception():
    # A philanthropist is an activist three steps up, through benefactor.
    assert kind(facts(P31=["Q5"], P106=["Q12362622"])) == Dropped("unmapped-kind", "philanthropist")
    assert kind(facts(P31=["Q5"], P106=["Q8359428"])) == Kept("activist", "politics")


def test_a_row_of_classes_takes_an_exception_too(tmp_path):
    row = {"kind": "show", "category": "film-tv", "classes": ["Q5398426"], "except": ["Q21191019"]}
    profile = custom(tmp_path, kinds=[row])
    assert kind(facts(P31=["Q21191019"]), profile) == Kept("tv-series", "film-tv")
    assert kind(facts(P31=["Q5398426"]), profile) == Kept("show", "film-tv")


def test_the_description_says_what_a_person_is_known_for():
    # Three of the occupations are a musician's and two an actor's.
    jobs = ["Q33999", "Q10800557", "Q177220", "Q639669", "Q36834"]
    assert kind(person(*jobs), languages=EN) == Kept("musician", "music")
    assert kind(person(*jobs, said="Canadian actor (born 1980)"), languages=EN) == Kept("actor", "film-tv")
    # Of two rows named, the first.
    assert kind(person(*jobs, said="American actress and singer"), languages=EN) == Kept("actor", "film-tv")
    assert kind(person(*jobs[:3], said="American singer and actress"), languages=EN) == Kept(
        "musician", "music"
    )


def test_a_priority_row_gives_way_to_the_description():
    jobs = ["Q43845", "Q131524", "Q82955"]
    assert kind(person(*jobs), languages=EN) == Kept("politician", "politics")
    said = "businessman and political figure (born 1971)"
    assert kind(person(*jobs, said=said), languages=EN) == Kept("businessperson", "tech-business")
    # Level with another row is not ahead of it.
    level = person("Q82955", "Q33999", said="American actor and politician")
    assert kind(level, languages=EN) == Kept("actor", "film-tv")


def test_a_priority_row_that_covers_most_is_not_argued_with():
    # A religious leader and preacher who is described as a philosopher first.
    buddha = person("Q15995642", "Q432386", "Q4964182", said="Indian philosopher and the founder of Buddhism")
    assert kind(buddha, languages=EN) == Kept("religious-figure", "religion")


def test_a_position_lends_its_name():
    # The description leads with the office and names an occupation after it.
    said = "president of the United States, businessman and television personality"
    trump = person("Q82955", "Q43845", posts=["Q11696"], said=said)
    assert kind(trump, languages=EN) == Kept("politician", "politics")


def test_positions_sort_only_a_person_no_occupation_does():
    # A general who governed a province stays a general.
    assert kind(person("Q47064", posts=["Q1400381"])) == Kept("military-leader", "history")
    assert kind(person(posts=["Q1400381"])) == Kept("politician", "politics")
    # An occupation no row takes sorts nobody, so the position still does.
    assert kind(person("Q3346582", posts=["Q1400381"])) == Kept("politician", "politics")
    assert kind(person(posts=["Q3346582"])) == Dropped("unmapped-kind", "UNHCR Goodwill Ambassador")


def test_a_position_held_three_times_counts_once():
    mufti = {"qid": "Q9000000201", "label": "Grand Mufti of somewhere", "p279": ["Q185992"]}
    held = person(posts=["Q9000000201", "Q1400381", "Q1400381", "Q1400381"])
    assert kind(held, refs=Refs([*REF_ROWS, mufti])) == Kept("religious-figure", "religion")


def test_what_a_person_is_part_of_sorts_only_one_nothing_else_does():
    companions, figure = "Q188711", Kept("religious-figure", "religion")
    assert kind(facts(P31=["Q5"], P361=[companions])) == figure
    # A companion who was a poet stays a writer.
    assert kind(facts(P31=["Q5"], P106=["Q49757"], P361=[companions])) == Kept("writer", "arts")
    # An occupation no row takes sorts nobody, so the group still does.
    assert kind(facts(P31=["Q5"], P106=["Q3346582"], P361=[companions])) == figure
    # A group counts by its own ID alone: what the refs hold of it must not change a kind.
    within = {"qid": "Q9000000301", "label": "some of the companions", "p279": [companions]}
    lone = facts(P31=["Q5"], P361=["Q9000000301"])
    assert kind(lone, refs=Refs([*REF_ROWS, within])) == Dropped("unmapped-kind", "")


def test_a_name_shared_by_every_language_is_read_in_each():
    dj = {"qid": "Q9000000202", "label": "DJ", "p279": ["Q639669"], "names": {"mul": ["DJ"]}}
    star = person("Q9000000202", "Q33999", "Q10800557", said="American DJ and actor")
    assert kind(star, refs=Refs([*REF_ROWS, dj]), languages=EN) == Kept("musician", "music")


def test_an_occupation_lends_its_own_name():
    # The musician row names singer, musician and composer. The rapper under it is the person's own.
    cube = person("Q2252262", "Q33999", "Q10800557", said="American rapper and actor")
    assert kind(cube, languages=EN) == Kept("musician", "music")


def test_an_occupation_as_near_to_two_rows_lends_its_name_to_neither():
    # The physician in "military physician" is the scientist row's own name.
    medic = person("Q4002666", said="American military physician")
    assert kind(medic, languages=EN) == Kept("scientist", "science")


def test_two_rows_named_at_one_place_go_by_what_they_cover():
    # "Writer" is an alias of the screenwriter too, and that row is the earlier one.
    kafka = person("Q36180", "Q6625963", "Q28389", said="Bohemian writer")
    assert kind(kafka, languages=EN) == Kept("writer", "arts")


def test_a_name_is_matched_by_whole_words():
    assert kind(person("Q33999", "Q177220", said="benefactor and singer"), languages=EN) == Kept(
        "musician", "music"
    )


def test_the_description_is_read_in_the_profiles_languages_in_order():
    jobs = ["Q33999", "Q177220", "Q639669"]
    star = facts(P31=["Q5"], P106=jobs, descriptions={"ar": "ممثلة مصرية", "en": "Egyptian singer"})
    assert kind(star, languages=["ar", "en"]) == Kept("actor", "film-tv")
    assert kind(star, languages=["en", "ar"]) == Kept("musician", "music")
    # A language that names no row leaves it to the next. One the profile lacks is not read.
    quiet = facts(P31=["Q5"], P106=jobs, descriptions={"ar": "فنانة مصرية", "en": "Egyptian actress"})
    assert kind(quiet, languages=["ar", "en"]) == Kept("actor", "film-tv")
    assert kind(quiet, languages=["ar"]) == Kept("musician", "music")


def test_names_and_descriptions_are_folded_alike():
    # The label is written with its vowel marks and the description without.
    singer = person("Q33999", "Q10800557", "Q177220", said="مغن مصري", lang="ar")
    assert kind(singer) == Kept("musician", "music")


def test_an_occupation_through_a_subclass():
    assert kind(facts(P31=["Q5"], P106=["Q10800557"])) == Kept("actor", "film-tv")


def test_an_entrepreneur_is_a_businessperson():
    assert kind(facts(P31=["Q5"], P106=["Q131524"])) == Kept("businessperson", "tech-business")


def test_an_unmapped_kind_names_its_class():
    assert kind(facts(P31=["Q1153767"])) == Dropped("unmapped-kind", "platform as a service")
    assert kind(facts(P31=["Q999", "Q1153767"])) == Dropped("unmapped-kind", "Q999")


def test_a_person_with_no_mapped_occupation():
    assert kind(facts(P31=["Q5"])) == Dropped("unmapped-kind", "")
    assert kind(facts(P31=["Q5"], P106=["Q3346582", "Q1"])) == Dropped(
        "unmapped-kind", "UNHCR Goodwill Ambassador"
    )


def test_wikimedia_pages_are_internal():
    assert kind(facts(P31=["Q4167836"])) == Dropped("internal")


def test_internal_through_a_subclass_and_ahead_of_any_kind():
    lists = Refs([{"qid": "Q100", "label": "list of films", "p279": ["Q13406463"]}])
    assert kind(facts(P31=["Q100"]), refs=lists) == Dropped("internal")
    assert kind(facts(P31=["Q11424", "Q13406463"])) == Dropped("internal")


def test_what_a_class_is_an_instance_of_makes_no_internal_page():
    # Read from Wikidata on 2026-12-25: a future event is to Wikidata a reason to deprecate a claim.
    reasons = Refs(
        [
            {"qid": "Q64728935", "label": "future event", "p31": ["Q27949697"], "p279": ["Q72867640"]},
            {"qid": "Q27949697", "label": "Wikidata reason for deprecated rank", "p279": ["Q21281405"]},
            {"qid": "Q21281405", "label": "Wikidata internal entity", "p279": ["Q17442446"]},
        ]
    )
    assert kind(facts(P31=["Q64728935"]), refs=reasons) == Dropped("unmapped-kind", "future event")


def test_a_claim_that_names_no_class_gives_no_kind():
    # Read from Wikidata on 2026-12-25: the Führer is filed as an instance of one television series, by name.
    named = Refs(
        [
            {"qid": "Q4164871", "label": "position", "p31": ["Q214339"], "p279": ["Q141749534"]},
            {"qid": "Q108532376", "label": "Titletown High", "p31": ["Q5398426"]},
        ]
    )
    assert kind(facts(P31=["Q4164871", "Q108532376"]), refs=named) == Dropped("unmapped-kind", "position")


def test_no_instance_of_at_all():
    assert kind(facts()) == Dropped("unmapped-kind", "")


def test_a_deprecated_occupation_is_ignored():
    assert kind(facts(P31=["Q5"], P106=["Q33999"], deprecated={"P106": ["Q82955"]})) == Kept(
        "actor", "film-tv"
    )


def test_a_person_is_classified_by_occupation_alone():
    assert kind(facts(P31=["Q5", "Q515"], P106=["Q33999"])) == Kept("actor", "film-tv")
    assert kind(facts(P31=["Q5", "Q515"])) == Dropped("unmapped-kind", "")


def test_a_thing_is_classified_by_class_alone():
    assert kind(facts(P31=["Q215380"], P106=["Q937857"])) == Kept("band", "music")
    assert kind(facts(P106=["Q937857"])) == Dropped("unmapped-kind", "")


def test_a_profile_renames_a_category(tmp_path):
    profile = custom(tmp_path, categories=["celebs"], mapping={"musician": "celebs"})
    assert kind(facts(P31=["Q5"], P106=["Q177220"]), profile) == Kept("musician", "celebs")


def test_a_category_the_profile_does_not_list(tmp_path):
    profile = custom(tmp_path, categories=["celebs"], mapping={"musician": "celebs"})
    assert kind(facts(P31=["Q110571169"]), profile) == Dropped("category-not-listed", "geography")


def test_a_profile_row_comes_first(tmp_path):
    row = {"kind": "holy-city", "category": "geography", "classes": ["Q692581"]}
    assert kind(facts(P31=MECCA), custom(tmp_path, kinds=[row])) == Kept("holy-city", "geography")


def test_a_row_can_be_held_to_its_own_class(tmp_path):
    # The profile's row comes first, so only its `steps` leaves a kind of city to the built-in row.
    row = {"kind": "metropolis", "category": "geography", "classes": ["Q515"], "steps": 0}
    profile = custom(tmp_path, kinds=[row])
    assert kind(facts(P31=["Q515"]), profile) == Kept("metropolis", "geography")
    assert kind(facts(P31=["Q110571169"]), profile) == Kept("city", "geography")


def test_steps_hold_a_row_of_people_too(tmp_path):
    row = {"kind": "stage-actor", "category": "film-tv", "occupations": ["Q33999"], "steps": 0}
    assert kind(person("Q10800557"), custom(tmp_path, kinds=[row])) == Kept("actor", "film-tv")


def test_a_mapping_reaches_a_profile_row(tmp_path):
    row = {"kind": "holy-city", "category": "geography", "classes": ["Q692581"]}
    profile = custom(tmp_path, kinds=[row], mapping={"holy-city": "religion"})
    assert kind(facts(P31=MECCA), profile) == Kept("holy-city", "religion")


def test_under_takes_one_instance_step_then_subclasses():
    assert REFS.under("Q1476165", {"Q82955"}) and REFS.distance("Q1476165", {"Q82955"}) == 3
    assert REFS.distance("Q12251224", {"Q2478141"}) == 3 and REFS.under("Q31711", {"Q2006518"})
    assert not REFS.under("Q3346582", {"Q82955"}) and REFS.distance("Q515", {"Q515"}) == 0
    assert REFS.distance("Q3346582", {"Q82955"}) is None


def test_the_instance_step_comes_first_and_only_once():
    refs = Refs(
        [{"qid": "A", "p279": ["B"], "p31": ["M"]}, {"qid": "B", "p31": ["C"]}, {"qid": "M", "p31": ["N"]}]
    )
    assert refs.distance("A", {"M"}) == 1 and refs.distance("A", {"B"}) == 1
    assert not refs.under("A", {"C"}) and not refs.under("A", {"N"})


def test_the_walk_stops_at_the_depth():
    chain = [{"qid": f"Q{n}", "p279": [f"Q{n + 1}"]} for n in range(1, 9)]
    refs = Refs([{"qid": "Q0", "p31": ["Q1"]}, *chain])
    assert refs.distance("Q1", {"Q5"}) == 4 and not refs.under("Q1", {"Q6"})
    assert refs.distance("Q1", {"Q6"}, depth=5) == 5 and not refs.under("Q1", {"Q3"}, depth=1)
    # The instance step does not use up a subclass step.
    assert refs.distance("Q0", {"Q5"}) == 5 and not refs.under("Q0", {"Q6"})


def test_the_shortest_way_and_the_nearest_target_count():
    assert REFS.distance("Q488111", {"Q33999"}) == 1
    assert REFS.distance("Q110571169", {"Q7930989", "Q515"}) == 1


def test_a_loop_of_subclasses_ends():
    loop = Refs([{"qid": "A", "p279": ["B"]}, {"qid": "B", "p279": ["A"]}])
    assert loop.distance("A", {"B"}) == 1 and not loop.under("A", {"C"})


def test_a_stored_row_with_nothing_in_it_reads_as_empty():
    refs = Refs([{"qid": "A", "label": None, "p31": None, "p279": None, "p17": None, "iso2": None}])
    assert refs.label("A") == "A" and refs.countries("A") == [] and refs.iso2("A") is None
    assert not refs.under("A", {"B"}) and refs.distance("A", {"A"}) == 0


def test_values_are_the_item_values_of_the_best_rank():
    claims = {
        "P27": [("item", "Q1", "normal"), ("item", "Q2", "preferred"), ("item", "Q3", "deprecated")],
        "P106": [("item", "Q4", "normal"), ("item", "Q5", "deprecated"), ("somevalue", "", "normal")],
        "P569": [("time", '{"precision":11,"time":"+1987-06-24T00:00:00Z"}', "normal")],
        "P19": [("somevalue", "", "preferred"), ("item", "Q6", "normal")],
    }
    thing = ThingFacts("Q9", {}, {}, claims)
    assert thing.values("P27") == ["Q2"] and thing.values("P106") == ["Q4"]
    assert thing.values("P569") == [] and thing.values("P19") == [] and thing.values("P999") == []


def test_has_means_a_value_known_or_unknown():
    thing = facts(P570=[SOME], P40=[NONE], P97=["Q1"], deprecated={"P39": ["Q2"]})
    assert thing.has("P570") and thing.has("P97")
    assert not thing.has("P40") and not thing.has("P39") and not thing.has("P999")


def test_every_built_in_row_is_well_formed():
    rows, internal = load_kinds(load_profile(REFERENCE))
    # A kind may have a second row with other `steps`, in the same category.
    assert len({(row.kind, row.steps) for row in rows}) == len(rows)
    assert len({(row.kind, row.category) for row in rows}) == len({row.kind for row in rows}) > 50
    for row in rows:
        ids = row.classes + row.occupations + (row.except_ or [])
        assert row.kind and row.category and ids and all(re.fullmatch("Q[0-9]+", i) for i in ids), row
    assert internal == {"Q4167836", "Q4167410", "Q13406463", "Q14204246", "Q17442446", "Q4663903"}


def test_the_reference_profiles_list_every_built_in_category():
    for name in ("reference-ar", "reference-en"):
        profile = load_profile(Path(f"profiles/{name}.yaml"))
        assert {row.category for row in load_kinds(profile)[0]} == set(profile.categories)
