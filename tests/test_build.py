from datetime import date

import pytest
from helpers import CITY, REFS, SOME, city, facts, page, reference, seed

from trivium.profile import Profile
from trivium.sources import pageviews, wikidata
from trivium.state import State
from trivium.things.build import build_things, candidates, regions, stored_months

MONTHS = ["2026-09", "2026-10", "2026-11"]
BOTH = ["ar.wikipedia", "en.wikipedia"]


def profile(**over):
    return Profile.model_validate(reference(**over))


def build(state, settings, **kw):
    candidates(state, settings, MONTHS)
    return build_things(state, settings, MONTHS, **kw)


def rows(state, table, columns, order="all"):
    return state.con.sql(f"select {columns} from {state.table(table)} order by {order}").fetchall()


def reasons(state):
    return dict(rows(state, "dropped", "page_id, reason"))


def test_candidates_are_the_top_pages_by_median(tmp_path):
    s = seed(tmp_path, [page(11, [10, 10, 10]), page(12, [0, 0, 900]), page(13, [5, 6, 7])])
    assert candidates(s, profile(candidates=2), MONTHS) == 2
    assert rows(s, "candidates", "page_id, views, monthly", "views desc") == [
        (11, 10.0, [10, 10, 10]),
        (13, 6.0, [5, 6, 7]),
    ]


def test_a_page_with_a_median_of_zero_is_no_candidate(tmp_path):
    s = seed(tmp_path, [page(11, [10, 10, 10]), page(12, [0, 0, 900]), page(13, [5, 6, 7])])
    assert candidates(s, profile(candidates=3), MONTHS) == 2
    assert rows(s, "candidates", "page_id") == [(11,), (13,)]


def test_each_wiki_of_the_profile_gives_its_own_top_pages(tmp_path):
    there = [page(n, [views] * 3, wiki="en.wikipedia") for n, views in [(21, 1000), (22, 900), (23, 800)]]
    s = seed(tmp_path, [page(11, [10, 10, 10]), page(12, [9, 9, 9]), page(13, [8, 8, 8]), *there])
    assert candidates(s, profile(candidates=2, wikis=BOTH), MONTHS) == 4
    assert rows(s, "candidates", "wiki, page_id") == [
        ("ar.wikipedia", 11),
        ("ar.wikipedia", 12),
        ("en.wikipedia", 21),
        ("en.wikipedia", 22),
    ]
    assert candidates(s, profile(candidates=2), MONTHS) == 2
    assert rows(s, "candidates", "wiki, page_id") == [("ar.wikipedia", 11), ("ar.wikipedia", 12)]


def test_pages_read_equally_often_are_taken_in_order_of_id(tmp_path):
    s = seed(tmp_path, [page(n, [10, 10, 10]) for n in (15, 12, 14, 11, 13)])
    candidates(s, profile(candidates=2), MONTHS)
    assert rows(s, "candidates", "page_id") == [(11,), (12,)]


def test_the_number_of_candidates_can_be_set_for_one_build(tmp_path):
    s = seed(tmp_path, [page(11, [10, 10, 10]), page(12, [9, 9, 9]), page(13, [8, 8, 8])])
    assert candidates(s, profile(candidates=2), MONTHS, limit=1) == 1
    assert rows(s, "candidates", "page_id") == [(11,)]


def test_a_candidate_carries_its_most_viewed_title(tmp_path):
    s = seed(tmp_path, [page(11, [10, 10, 15])])
    # Read as "رياض" 20 times over the months and as "الرياض" 15 times, all in one month.
    for month, title, views in zip(MONTHS, ["رياض", "رياض", "الرياض"], [10, 10, 15], strict=True):
        s.write(
            f"pageviews/ar.wikipedia/{month}",
            [{"page_id": 11, "views": views, "title": title}],
            pageviews.VIEWS,
        )
    candidates(s, profile(), MONTHS)
    assert rows(s, "candidates", "page_id, title") == [(11, "رياض")]


def test_titles_read_equally_often_give_the_first_in_order(tmp_path):
    s = seed(tmp_path, [page(11, [10, 10, 10])])
    for month, title in zip(MONTHS, ["ج", "ب", "ا"], strict=True):
        s.write(
            f"pageviews/ar.wikipedia/{month}", [{"page_id": 11, "views": 10, "title": title}], pageviews.VIEWS
        )
    candidates(s, profile(), MONTHS)
    assert rows(s, "candidates", "title") == [("ا",)]


def test_only_the_months_asked_count(tmp_path):
    riyadh = page(11, [9000, 100, 100, 100], qrank=5000, facts=facts("Q11", **CITY))
    s = seed(tmp_path, [riyadh], months=["2026-08", *MONTHS], total_views=10_000)
    build(s, profile())
    assert rows(s, "candidates", "monthly") == [([100, 100, 100],)]
    assert rows(s, "things", "fame_parts.views, fame_parts.affinity") == [(100.0, 1.0)]


def test_regions_follow_country_citizenship_origin_and_league():
    assert regions(facts(P31=["Q5"], P27=["Q45"], P118=["Q255633"]), REFS) == ["PT", "SA"]
    assert regions(facts(P27=["Q124943"]), REFS) == []  # a former country has no code
    assert regions(facts(P17=["Q851"]), REFS) == ["SA"] and regions(facts(P495=["Q45"]), REFS) == ["PT"]
    assert regions(facts(P17=["Q851"], P27=["Q851"], P495=["Q45"]), REFS) == ["PT", "SA"]


def test_every_reason_for_dropping(tmp_path):
    s = seed(
        tmp_path,
        [
            page(11, [9, 9, 9], facts=facts("Q11", P17=["Q851"], **CITY)),
            page(12, [8, 8, 8], missing=True),
            # No article keeps its own reason, though programs read it.
            page(13, [8, 8, 8], ns=14, mobile=0),
            page(14, [8, 8, 8], qid=None),
            page(15, [8, 8, 8], facts=facts("Q15", P31=["Q4167836"])),
            page(16, [8, 8, 8], facts=facts("Q16", P31=["Q1153767"])),
            page(17, [8, 8, 8], facts=facts("Q17", P31=["Q5"], P106=["Q82955"])),
            page(
                18,
                [8, 8, 8],
                wiki="en.wikipedia",
                title="Somewhere",
                facts=facts("Q18", labels={"en": "Somewhere"}, **CITY),
            ),
            page(19, [8, 8, 8], title="كلب (جنس)", facts=facts("Q19", **CITY)),
            page(20, [1, 1, 1], facts=facts("Q20", **CITY)),
            page(21, [800, 800, 800], mobile=0.01, facts=facts("Q21", **CITY)),
        ],
    )
    p = profile(categories=["geography"], exclude=["adult", "adult-words"], keep=1, wikis=BOTH)
    candidates(s, p, MONTHS)
    counts = build_things(s, p, MONTHS)
    assert reasons(s) == {
        12: "missing-page",
        13: "not-article",
        14: "no-item",
        15: "internal",
        16: "unmapped-kind",
        17: "category-not-listed",
        18: "no-name",
        19: "excluded:adult-words",
        20: "below-cut",
        21: "automated",
    }
    assert rows(s, "things", "id, fame, regions") == [("wd:Q11", 1.0, ["SA"])]
    assert counts == {"kept": 1, **dict.fromkeys(reasons(s).values(), 1)}


def test_a_dropped_row_says_what_and_why(tmp_path):
    s = seed(
        tmp_path,
        [
            page(12, [9, 9, 9], missing=True),
            page(13, [8, 8, 8], ns=14),
            page(14, [7, 7, 7], qid=None),
            page(15, [6, 6, 6]),
            page(16, [5, 5, 5], facts=facts("Q16", P31=["Q1153767"])),
            page(17, [4, 4, 4], facts=facts("Q17", P31=["Q5"], P106=["Q82955"])),
        ],
    )
    build(s, profile(categories=["geography"]))
    assert rows(s, "dropped", "page_id, wiki, title, qid, views, reason, detail") == [
        (12, "ar.wikipedia", "صفحة_12", None, 9.0, "missing-page", ""),
        (13, "ar.wikipedia", "صفحة 13", "Q13", 8.0, "not-article", ""),
        (14, "ar.wikipedia", "صفحة 14", None, 7.0, "no-item", ""),
        (15, "ar.wikipedia", "صفحة 15", "Q15", 6.0, "no-item", "Q15"),  # the page names an item never stored
        (16, "ar.wikipedia", "صفحة 16", "Q16", 5.0, "unmapped-kind", "platform as a service"),
        (17, "ar.wikipedia", "صفحة 17", "Q17", 4.0, "category-not-listed", "politics"),
    ]


def test_an_item_that_says_nothing_of_itself_is_dropped_not_lost(tmp_path):
    s = seed(tmp_path, [page(11, [5, 5, 5], facts=facts("Q11", labels={"ar": "شيء"}))])
    assert build(s, profile()) == {"kept": 0, "unmapped-kind": 1}
    assert rows(s, "dropped", "page_id, qid, reason, detail") == [(11, "Q11", "unmapped-kind", "")]


def test_an_unmapped_thing_is_filed_under_its_lowest_numbered_class(tmp_path):
    s = seed(tmp_path, [page(16, [5, 5, 5], facts=facts("Q16", P31=["Q1153767", "Q268592"]))])
    build(s, profile())
    assert rows(s, "dropped", "reason, detail") == [("unmapped-kind", "Q268592")]


def test_every_page_of_a_dropped_thing_gets_a_row(tmp_path):
    s = seed(
        tmp_path,
        [
            page(11, [30, 30, 30], title="الرياض", facts=facts("Q11", **CITY)),
            page(21, [20, 20, 20], wiki="en.wikipedia", qid="Q11", title="Riyadh"),
            city(12, [500, 500, 500]),
        ],
    )
    counts = build(s, profile(wikis=BOTH), keep=1)
    assert rows(s, "dropped", "wiki, page_id, title, qid, views, reason") == [
        ("ar.wikipedia", 11, "الرياض", "Q11", 30.0, "below-cut"),
        ("en.wikipedia", 21, "Riyadh", "Q11", 20.0, "below-cut"),
    ]
    assert counts == {"kept": 1, "below-cut": 2}


def test_a_thing_is_as_read_as_its_median_month_over_all_its_pages(tmp_path):
    riyadh = facts("Q11", **CITY)
    s = seed(
        tmp_path, [page(11, [10, 0, 30], facts=riyadh), page(21, [0, 20, 5], wiki="en.wikipedia", qid="Q11")]
    )
    build(s, profile(wikis=BOTH))
    # The months add up to 10, 20 and 35. The pages' own medians, 10 and 5, would add up to 15.
    assert rows(s, "things", "fame_parts.views") == [(20.0,)]


def test_the_name_uses_the_page_of_its_own_language(tmp_path):
    s = seed(
        tmp_path,
        [
            page(11, [10, 10, 10], title="الرياض", facts=facts("Q11", **CITY)),
            page(21, [90, 90, 90], wiki="en.wikipedia", qid="Q11", title="Riyadh"),
        ],
    )
    build(s, profile(wikis=BOTH, languages=["ar", "en"]))
    assert rows(s, "things", "names.ar.name, names.en.name") == [("الرياض", "Riyadh")]


def test_the_most_viewed_page_of_a_language_names_the_thing(tmp_path):
    s = seed(
        tmp_path,
        [
            page(11, [5, 5, 5], title="الأولى", facts=facts("Q11", **CITY)),
            page(12, [9, 9, 9], title="الثانية", qid="Q11"),
            page(13, [7, 7, 7], title="الثالثة", qid="Q11"),
        ],
    )
    build(s, profile())
    assert rows(s, "things", "names.ar.name") == [("الثانية",)]


def test_a_language_the_thing_has_no_name_in_is_left_empty(tmp_path):
    s = seed(tmp_path, [page(11, [9, 9, 9], title="الرياض", facts=facts("Q11", **CITY))])
    build(s, profile(languages=["ar", "en"]))
    assert rows(s, "things", "names.ar.name, names.en") == [("الرياض", None)]


def test_a_thing_carries_its_kind_its_name_and_the_spellings_to_accept(tmp_path):
    riyadh = facts("Q11", labels={"ar": "مدينة الرياض", "en": "Riyadh"}, aliases={"ar": ["رياض"]}, **CITY)
    s = seed(tmp_path, [page(11, [9, 9, 9], title="الرياض (مدينة)", facts=riyadh)])
    build(s, profile(languages=["ar", "en"]))
    assert rows(s, "things", "id, kind, category, names") == [
        (
            "wd:Q11",
            "city",
            "geography",
            {
                "ar": {"name": "الرياض", "accept": ["مدينة الرياض", "رياض"]},
                "en": {"name": "Riyadh", "accept": []},
            },
        )
    ]


def test_the_wiki_s_title_is_screened_with_its_note(tmp_path):
    s = seed(tmp_path, [city(11, [9, 9, 9], title="كلب (جنس)", dump_title="كلب")])
    build(s, profile())
    assert reasons(s) == {11: "excluded:adult-words"}


def test_every_page_of_a_thing_is_screened(tmp_path):
    town = [city(11, [9, 9, 9], title="مدينة"), page(12, [2, 2, 2], title="مدينة سكس", qid="Q11")]
    s = seed(tmp_path, town)
    build(s, profile())
    assert reasons(s) == {11: "excluded:adult-words", 12: "excluded:adult-words"}


def test_the_dump_title_is_screened_too(tmp_path):
    s = seed(tmp_path, [city(11, [9, 9, 9], title="مدينة", dump_title="سكس_مدينة")])
    build(s, profile())
    assert reasons(s) == {11: "excluded:adult-words"}


@pytest.mark.parametrize("labels", [{"ar": "مدينة سكس"}, {"en": "XXX City"}])
def test_every_name_and_label_is_screened(tmp_path, labels):
    s = seed(tmp_path, [page(11, [9, 9, 9], title="مدينة", facts=facts("Q11", labels=labels, **CITY))])
    build(s, profile(languages=["ar", "en"]))
    assert reasons(s) == {11: "excluded:adult-words"}


def test_a_rule_reads_the_property_it_names(tmp_path):
    club = facts("Q11", P641=["Q2736"], **CITY)
    s = seed(tmp_path, [page(11, [9, 9, 9], facts=club), city(12, [8, 8, 8])])
    rule = {"no-football": {"property": "P641", "under": ["Q2736"]}}
    build(s, profile(exclude=["no-football"], exclusions=rule))
    assert reasons(s) == {11: "excluded:no-football"}


def test_a_rule_about_the_living_is_told_who_has_died(tmp_path):
    alive = facts("Q11", P31=["Q5"], P106=["Q82955"])
    dead = facts("Q12", P31=["Q5"], P106=["Q82955"], P570=[SOME])
    s = seed(tmp_path, [page(11, [9, 9, 9], facts=alive), page(12, [8, 8, 8], facts=dead)])
    build(s, profile(exclude=["the-living"], exclusions={"the-living": {"living": True}}))
    assert reasons(s) == {11: "excluded:the-living"}
    assert rows(s, "things", "id, kind") == [("wd:Q12", "politician")]


def test_a_person_is_sorted_by_description_and_by_position(tmp_path):
    star = facts("Q21", P31=["Q5"], P106=["Q33999", "Q177220", "Q639669"], descriptions={"ar": "ممثلة مصرية"})
    governor = facts("Q22", P31=["Q5"], P39=["Q1400381"])
    s = seed(tmp_path, [page(21, [9, 9, 9], facts=star), page(22, [8, 8, 8], facts=governor)])
    build(s, profile())
    assert rows(s, "things", "id, kind") == [("wd:Q21", "actor"), ("wd:Q22", "politician")]


def test_a_season_is_told_what_it_is_a_season_of(tmp_path):
    season = facts("Q31", P31=["Q27020041"], P3450=["Q255633"])
    s = seed(tmp_path, [page(31, [9, 9, 9], facts=season)])
    build(s, profile())
    assert rows(s, "things", "id, kind") == [("wd:Q31", "football-competition")]


def test_a_person_is_told_what_they_are_part_of(tmp_path):
    companion = facts("Q41", P31=["Q5"], P361=["Q188711"])
    s = seed(tmp_path, [page(41, [9, 9, 9], facts=companion)])
    build(s, profile())
    assert rows(s, "things", "id, kind") == [("wd:Q41", "religious-figure")]


def test_fame_runs_from_one_down(tmp_path):
    s = seed(tmp_path, [city(11, [10] * 3), city(12, [40] * 3), city(13, [20] * 3), city(14, [30] * 3)])
    build(s, profile())
    assert rows(s, "things", "id, fame", "fame desc") == [
        ("wd:Q12", 1.0),
        ("wd:Q14", 0.75),
        ("wd:Q13", 0.5),
        ("wd:Q11", 0.25),
    ]


def test_fame_blends_views_affinity_and_home(tmp_path):
    riyadh = page(11, [100, 100, 100], qrank=5000, facts=facts("Q11", P17=["Q851"], **CITY))
    elsewhere = page(21, [700, 700, 700], wiki="en.wikipedia")
    s = seed(tmp_path, [riyadh, elsewhere], total_views=10_000)
    build(s, profile())
    # 1% of what the audience reads against 0.5% of what the world reads: affinity 1.
    # The reference profile weighs it 0.05 and home 0.15, on top of log10(101).
    assert rows(s, "things", "fame_parts") == [
        ({"views": 100.0, "affinity": 1.0, "home": True, "raw": 2.204321},)
    ]


def test_the_audience_is_every_wiki_of_the_profile_together(tmp_path):
    riyadh = page(11, [100, 100, 100], qrank=5000, facts=facts("Q11", **CITY))
    s = seed(tmp_path, [riyadh, page(21, [700, 700, 700], wiki="en.wikipedia")], total_views=10_000)
    build(s, profile(wikis=BOTH))
    assert rows(s, "things", "fame_parts.affinity") == [(0.0,)]


def test_a_page_read_by_programs_adds_nothing_to_its_thing(tmp_path):
    riyadh = facts("Q11", **CITY)
    s = seed(
        tmp_path,
        [
            page(11, [10, 10, 10], facts=riyadh),
            page(21, [900, 900, 900], wiki="en.wikipedia", qid="Q11", mobile=0.02),
        ],
    )
    build(s, profile(wikis=BOTH))
    assert rows(s, "things", "fame_parts.views") == [(10.0,)]
    assert rows(s, "dropped", "page_id, views, reason, detail") == [(21, 900.0, "automated", "2% mobile")]


def test_a_page_is_judged_by_the_month_its_views_come_from(tmp_path):
    # Programs read it in one month of three. The median month is people's, and so are its views.
    s = seed(tmp_path, [city(11, [100, 100, 100_000], mobile=[0.8, 0.8, 0])])
    assert build(s, profile()) == {"kept": 1}
    assert rows(s, "things", "fame_parts.views") == [(100.0,)]


def test_between_two_middle_months_both_are_judged(tmp_path):
    # Of an even number of months the views are the mean of the middle two, so the two are judged as one:
    # programs that read most of the pair drop the page, and programs that read a small part do not.
    pages = [city(11, [100, 100_000], mobile=[0.8, 0]), city(12, [100, 300], mobile=[0.8, 0])]
    s = seed(tmp_path, pages, months=MONTHS[:2])
    candidates(s, profile(), MONTHS[:2])
    build_things(s, profile(), MONTHS[:2])
    assert reasons(s) == {11: "automated"}


def test_the_least_share_from_phones_comes_from_the_profile(tmp_path):
    s = seed(tmp_path, [city(11, [1000, 1000, 1000], mobile=0.02)])
    assert build(s, profile(fame={"min_mobile_share": 0.01})) == {"kept": 1}


def test_a_word_in_another_spelling_takes_the_spelling_and_not_the_thing(tmp_path):
    games = facts("Q11", aliases={"ar": ["دورة XXX", "لندن 2012"]}, **CITY)
    s = seed(
        tmp_path,
        [
            page(11, [9, 9, 9], title="أولمبياد لندن", facts=games),
            page(12, [8, 8, 8], title="سوبر بول XXX", facts=facts("Q12", **CITY)),
        ],
    )
    build(s, profile(exclude=["adult-words"]))
    assert reasons(s) == {12: "excluded:adult-words"}
    assert rows(s, "things", "names.ar.accept") == [(["لندن 2012"],)]


def test_a_rule_on_the_share_from_phones_spares_what_is_home(tmp_path):
    bait = {"all": [{"min_mobile_share": 0.97}, {"home": False}]}
    s = seed(
        tmp_path,
        [
            city(11, [1000, 1000, 1000], mobile=0.98),
            page(12, [900, 900, 900], mobile=0.98, facts=facts("Q12", P17=["Q851"], **CITY)),
            city(13, [800, 800, 800], mobile=0.9),
        ],
    )
    build(s, profile(exclude=["search-bait"], exclusions={"search-bait": bait}))
    assert reasons(s) == {11: "excluded:search-bait"}


def test_the_weights_and_the_clamp_come_from_the_profile(tmp_path):
    riyadh = page(11, [100, 100, 100], qrank=5000, facts=facts("Q11", P17=["Q851"], **CITY))
    s = seed(tmp_path, [riyadh], total_views=10_000)
    build(s, profile(fame={"w_affinity": 1.0, "w_home": 2.0, "affinity_clamp": 0.5}))
    assert rows(s, "things", "fame_parts.affinity, fame_parts.raw") == [(0.5, 4.504321)]


def test_a_thing_from_elsewhere_gets_no_home_boost(tmp_path):
    s = seed(tmp_path, [page(11, [100, 100, 100], facts=facts("Q11", P17=["Q45"], **CITY))])
    build(s, profile())
    assert rows(s, "things", "regions, fame_parts") == [
        (["PT"], {"views": 100.0, "affinity": 0.0, "home": False, "raw": 2.004321})
    ]


def test_fame_and_its_parts_are_rounded_to_six_places(tmp_path):
    first = page(11, [150, 150, 150], qrank=5000, facts=facts("Q11", **CITY))
    s = seed(tmp_path, [first, city(12, [20, 20, 20]), city(13, [10, 10, 10])], total_views=10_000)
    build(s, profile())
    assert rows(s, "things", "fame, fame_parts.affinity, fame_parts.raw", "fame desc") == [
        (1.0, 1.584963, 2.258225),
        (0.666667, 0.0, 1.322219),
        (0.333333, 0.0, 1.041393),
    ]


def test_equal_things_are_settled_by_id(tmp_path):
    s = seed(tmp_path, [city(n, [8, 8, 8]) for n in (9, 12, 101, 10, 11, 8)])
    assert build(s, profile(), keep=5) == {"kept": 5, "below-cut": 1}
    assert rows(s, "things", "id", "fame desc") == [
        ("wd:Q10",),
        ("wd:Q101",),
        ("wd:Q11",),
        ("wd:Q12",),
        ("wd:Q8",),
    ]


def test_things_equal_after_rounding_are_settled_by_id_too(tmp_path):
    # Their scores differ in the seventh place, which the table does not keep.
    s = seed(tmp_path, [city(9, [10_000_005] * 3), city(11, [10_000_000] * 3)])
    build(s, profile())
    assert rows(s, "things", "id, fame_parts.raw", "fame desc") == [("wd:Q11", 7.0), ("wd:Q9", 7.0)]


def test_the_cut_can_be_set_for_one_build(tmp_path):
    s = seed(tmp_path, [city(11, [10] * 3), city(12, [40] * 3), city(13, [20] * 3)])
    assert build(s, profile(keep=3), keep=2) == {"kept": 2, "below-cut": 1}
    assert rows(s, "things", "id, fame", "fame desc") == [("wd:Q12", 1.0), ("wd:Q13", 0.5)]


def test_stored_months_needs_every_wiki(tmp_path):
    s = seed(tmp_path, [page(11, [5, 5, 5]), page(21, [5, 5, 5], wiki="en.wikipedia")])
    kept = (
        f"select * from {s.table('pageview_months')} where not (wiki = 'en.wikipedia' and month = '2026-09')"
    )
    s.write("pageview_months", kept)
    assert stored_months(s, profile(wikis=BOTH, fame={"months": 3})) == ["2026-10", "2026-11"]
    assert stored_months(s, profile(fame={"months": 3})) == MONTHS
    with pytest.raises(ValueError, match="trivium fame"):
        stored_months(State(tmp_path / "empty"), profile())


def test_stored_months_are_the_newest_ones_oldest_first(tmp_path):
    s = seed(tmp_path, [page(11, [5, 5, 5, 5])], months=["2026-08", *MONTHS])
    assert stored_months(s, profile(fame={"months": 3})) == MONTHS
    assert stored_months(s, profile(fame={"months": 2})) == ["2026-10", "2026-11"]
    assert stored_months(s, profile()) == ["2026-08", *MONTHS]


def test_months_with_no_stored_total_cannot_be_built_from(tmp_path):
    s = seed(tmp_path, [city(11, [9, 9, 9])])
    candidates(s, profile(), MONTHS)
    s.path("pageview_months").unlink()
    with pytest.raises(ValueError, match="2026-09, 2026-10, 2026-11"):
        build_things(s, profile(), MONTHS)


def test_more_things_than_one_read_of_the_table_holds(tmp_path):
    s = seed(tmp_path, [city(n, [10 * n] * 3) for n in range(1, 1206)])
    assert build(s, profile()) == {"kept": 1205}
    assert rows(s, "things", "count(*), count(distinct id), min(fame), max(fame)") == [
        (1205, 1205, 0.00083, 1.0)
    ]


def test_only_current_claims_count(tmp_path):
    s = seed(tmp_path, [page(11, [9, 9, 9], facts=facts("Q11", **CITY))])
    # Riyadh was last seen with a country on 1 December. The item was checked again on the 24th.
    old = {
        "qid": "Q11",
        "property": "P17",
        "value_type": "item",
        "value": "Q851",
        "rank": "normal",
        "qualifiers": "{}",
        "claim_hash": "P17:old",
        "first_seen": date(2026, 11, 1),
        "last_seen": date(2026, 12, 1),
    }
    s.merge("claims", [old], wikidata.CLAIMS, ["qid", "claim_hash"])
    build(s, profile())
    assert rows(s, "things", "id, regions, fame_parts.home") == [("wd:Q11", [], False)]


def test_a_state_where_nothing_was_fetched_still_builds(tmp_path):
    s = seed(tmp_path, [city(11, [9, 9, 9])])
    for name in ("entities", "claims", "refs", "qrank", "qrank_meta"):
        s.path(name).unlink()
    assert build(s, profile()) == {"kept": 0, "no-item": 1}
    s.path("pages").unlink()
    assert build(s, profile()) == {"kept": 0, "missing-page": 1}
    assert rows(s, "things", "id, fame_parts.raw, names.ar.name") == []
