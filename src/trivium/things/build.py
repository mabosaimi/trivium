import json
from collections import Counter
from collections.abc import Iterator, Sequence

from trivium.profile import Profile
from trivium.sources.pageviews import MONTHS
from trivium.sources.qrank import META, QRANK
from trivium.sources.wiki import PAGES, lang_of
from trivium.sources.wikidata import CLAIMS, ENTITIES, REFS
from trivium.state import State, quote
from trivium.things.facts import Refs, ThingFacts
from trivium.things.fame import affinity, median_views, raw_fame
from trivium.things.kinds import PART_OF, SEASON_OF, Dropped, classify, load_kinds
from trivium.things.names import name_in
from trivium.things.screening import Signals, excluded_by, keywords, load_rules, rule_properties, words

CANDIDATES = {
    "wiki": "VARCHAR",
    "page_id": "BIGINT",
    "title": "VARCHAR",
    "views": "DOUBLE",
    "monthly": "BIGINT[]",
    # The share of its views that came from phones, in the month its views are taken from.
    "mobile": "DOUBLE",
}
DROPPED = {
    "wiki": "VARCHAR",
    "page_id": "BIGINT",
    "title": "VARCHAR",
    "qid": "VARCHAR",
    "views": "DOUBLE",
    "reason": "VARCHAR",
    "detail": "VARCHAR",
}
# What kinds and regions are read from, and the date of death a rule about the living reads.
READ = {"P31", "P106", "P39", PART_OF, SEASON_OF, "P17", "P27", "P495", "P118", "P570"}
# True for a page `p` that is an article with an item. A page the wiki does not know has no namespace.
ARTICLE = "coalesce(p.ns = 0 and p.qid is not null, false)"


class NoMonths(ValueError):
    """The state holds no page views to build from."""


def _wikis(profile: Profile) -> list[str]:
    return list(dict.fromkeys(profile.audience.wikis))


def stored_months(state: State, profile: Profile) -> list[str]:
    """The newest `fame.months` months that every wiki of the profile has, oldest first."""
    wikis = _wikis(profile)
    rows = state.con.execute(
        f"select month from {state.table('pageview_months', MONTHS)} where list_contains(?, wiki) "
        "group by month having count(distinct wiki) = ? order by month desc limit ?",
        [wikis, len(wikis), profile.fame.months],
    ).fetchall()
    if not rows:
        raise NoMonths("no month of page views is stored for every wiki: run `trivium fame` first")
    return sorted(month for (month,) in rows)


def candidates(state: State, profile: Profile, months: Sequence[str], limit: int | None = None) -> int:
    """Stores each wiki's most-read pages by their median month. Returns how many."""
    top = profile.things.candidates if limit is None else limit
    read = " union all ".join(
        f"select {quote(wiki)} as wiki, {slot} as slot, page_id, views, title, mobile "
        f"from {state.table(f'pageviews/{wiki}/{month}')}"
        for wiki in _wikis(profile)
        for slot, month in enumerate(months)
    )
    monthly, phones = (
        ", ".join(f"coalesce(sum({column}) filter (where slot = {slot}), 0)" for slot in range(len(months)))
        for column in ("views", "mobile")
    )
    # Where the median month sits among the months in order of views. Of an even number it is the middle two.
    low, high = (len(months) + 1) // 2, (len(months) + 2) // 2
    return state.write(
        "candidates",
        f"""
        with read as ({read}),
        titled as (select wiki, page_id, title, sum(views) as seen from read group by wiki, page_id, title),
        named as (
            select wiki, page_id, first(title order by seen desc, title) as title
            from titled group by wiki, page_id
        ),
        counted as (
            select wiki, page_id, cast([{monthly}] as BIGINT[]) as monthly, cast([{phones}] as BIGINT[]) as phones
            from read group by wiki, page_id
        ),
        ranked as (
            select wiki, page_id, list_median(monthly) as views, monthly,
                list_sort(list_zip(monthly, phones)) as sorted
            from counted
        )
        select wiki, page_id, title, views, monthly,
            (sorted[{low}][2] + sorted[{high}][2]) / (sorted[{low}][1] + sorted[{high}][1]) as mobile
        from ranked join named using (wiki, page_id)
        where views > 0
        qualify row_number() over (partition by wiki order by views desc, page_id) <= {int(top)}
        order by wiki, views desc, page_id
        """,
    )


def candidate_pages(state: State, wiki: str) -> list[int]:
    rows = state.con.execute(
        f"select page_id from {state.table('candidates')} where wiki = ? order by views desc, page_id", [wiki]
    ).fetchall()
    return [page for (page,) in rows]


def article_items(state: State) -> list[str]:
    """The Wikidata IDs of the candidates that are articles."""
    rows = state.con.execute(
        f"select distinct p.qid from {state.table('candidates')} as c "
        f"join {state.table('pages', PAGES)} as p using (wiki, page_id) where {ARTICLE} order by 1"
    ).fetchall()
    return [qid for (qid,) in rows]


def regions(thing: ThingFacts, refs: Refs) -> list[str]:
    """The ISO codes of the countries the thing belongs to: by place, citizenship, origin or league."""
    countries = [value for prop in ("P17", "P27", "P495") for value in thing.values(prop)]
    countries += [country for league in thing.values("P118") for country in refs.countries(league)]
    return sorted({code for country in countries if (code := refs.iso2(country))})


def thing_columns(languages: Sequence[str]) -> dict[str, str]:
    """The things table's columns: its names are a struct with one member for each language."""
    names = ", ".join(f'"{lang}" STRUCT("name" VARCHAR, "accept" VARCHAR[])' for lang in languages)
    return {
        "id": "VARCHAR",
        "kind": "VARCHAR",
        "category": "VARCHAR",
        "regions": "VARCHAR[]",
        "fame": "DOUBLE",
        "fame_parts": "STRUCT(views DOUBLE, affinity DOUBLE, home BOOLEAN, raw DOUBLE)",
        "names": f"STRUCT({names})",
    }


def _refs(state: State) -> Refs:
    read = ["qid", "label", "p31", "p279", "p17", "iso2", "names"]
    rows = state.con.execute(f"select {', '.join(read)} from {state.table('refs', REFS)}").fetchall()
    return Refs({**dict(zip(read, row, strict=True)), "names": json.loads(row[-1] or "{}")} for row in rows)


def _audience(state: State, profile: Profile, months: Sequence[str]) -> float:
    """The views of the profile's wikis together in an average month."""
    (total,) = state.con.execute(
        f"select sum(total_views) from {state.table('pageview_months', MONTHS)} "
        "where list_contains(?, wiki) and list_contains(?, month)",
        [_wikis(profile), list(months)],
    ).fetchone()
    if not total:
        raise NoMonths(f"no page views are stored for {', '.join(months)}")
    return total / len(months)


def _others(state: State, least: float) -> list[dict]:
    """A `dropped` row for each candidate that is not an article with an item, or is read by programs."""
    rows = state.con.execute(
        f"""
        select c.wiki, c.page_id, coalesce(p.title, c.title), p.qid, c.views,
            case when {ARTICLE} then 'automated'
                when coalesce(p.missing, true) then 'missing-page'
                when p.ns <> 0 then 'not-article' else 'no-item' end,
            case when {ARTICLE} then printf('%.0f%% mobile', 100 * c.mobile) else '' end
        from {state.table("candidates")} as c
        left join {state.table("pages", PAGES)} as p using (wiki, page_id)
        where not {ARTICLE} or c.mobile < ?
        """,
        [least],
    ).fetchall()
    return [dict(zip(DROPPED, row, strict=True)) for row in rows]


def _items(state: State, properties: set[str], least: float) -> Iterator[tuple]:
    """Each item among the candidates people read: its pages, most-viewed first, and what is stored of it."""
    entities = state.table("entities", ENTITIES)
    # The state does not keep the order of an item's claims, so they are read in one that never changes.
    cursor = state.con.cursor().execute(
        f"""
        with page as (
            select c.wiki, c.page_id, p.title, c.title as dump_title, c.views, c.monthly, c.mobile, p.qid
            from {state.table("candidates")} as c
            join {state.table("pages", PAGES)} as p using (wiki, page_id)
            where {ARTICLE} and c.mobile >= ?
        ),
        item as (
            select qid, list({{'wiki': wiki, 'page_id': page_id, 'title': title, 'dump_title': dump_title,
                'views': views, 'monthly': monthly, 'mobile': mobile}} order by views desc, wiki, page_id) as pages
            from page group by qid
        ),
        fact as (
            select c.qid, list({{'property': c.property, 'value_type': c.value_type, 'value': c.value,
                'rank': c.rank}} order by c.property, try_cast(substr(c.value, 2) as bigint), c.value,
                c.claim_hash) as claims
            from {state.table("claims", CLAIMS)} as c
            join {entities} as e on e.qid = c.qid and e.checked_on = c.last_seen
            where c.property in ({", ".join(quote(prop) for prop in sorted(properties))})
                and c.qid in (select qid from item)
            group by c.qid
        )
        select i.qid, i.pages, e.qid is not null, e.labels, e.aliases, e.descriptions, f.claims, q.qrank
        from item as i
        left join {entities} as e on e.qid = i.qid
        left join fact as f on f.qid = i.qid
        left join {state.table("qrank", QRANK)} as q on q.qid = i.qid
        """,
        [least],
    )
    while rows := cursor.fetchmany(1000):
        yield from rows


def sort_things(
    state: State, profile: Profile, months: Sequence[str], keep: int | None = None
) -> tuple[list[dict], list[dict]]:
    """Sorts the candidates: the things kept, best known first, and a row for each page dropped.

    The pages left out before any rule saw their item come first among the dropped.
    """
    rules = load_rules(profile)
    kinds, internal = load_kinds(profile)
    refs = _refs(state)
    audience = _audience(state, profile, months)
    (world,) = state.con.execute(f"select max(total) from {state.table('qrank_meta', META)}").fetchone()
    fame, home, languages = profile.fame, set(profile.audience.home), profile.audience.languages
    banned = [(found, allowed) for keyword, allowed in keywords(rules).items() if (found := words(keyword))]

    def judge(thing: ThingFacts, pages: list[dict], qrank: int | None) -> dict | Dropped:
        sorted_as = classify(thing, kinds, internal, refs, profile.categories, languages)
        if isinstance(sorted_as, Dropped):
            return sorted_as
        titles = {lang_of(page["wiki"]): page["title"] for page in reversed(pages)}
        names = {lang: name_in(thing, lang, titles.get(lang)) for lang in languages}
        if not any(names.values()):
            return Dropped("no-name")
        # A banned word in a name, a label or a title takes the thing. In another spelling it takes only
        # that spelling: the London Olympics are also the "Games of the XXX Olympiad".
        texts = [name["name"] for name in names.values() if name]
        texts += [label for lang in languages if (label := thing.labels.get(lang))]
        texts += [page[title] for page in pages for title in ("title", "dump_title")]
        for name in filter(None, names.values()):
            name["accept"] = [
                spelling
                for spelling in name["accept"]
                if not any(word <= words(spelling) and thing.qid not in allowed for word, allowed in banned)
            ]
        where = regions(thing, refs)
        at_home = any(code in home for code in where)
        # Over all of its pages, each weighing what it is read.
        phones = sum(page["views"] * page["mobile"] for page in pages) / sum(page["views"] for page in pages)
        if rule := excluded_by(thing, texts, rules, refs, Signals(phones, at_home)):
            return Dropped(f"excluded:{rule}")
        views = median_views([sum(month) for month in zip(*(page["monthly"] for page in pages), strict=True)])
        near = affinity(views / audience, qrank / world if qrank and world else None, fame.affinity_clamp)
        raw = raw_fame(views, near, at_home, fame.w_affinity, fame.w_home)
        parts = {"views": views, "affinity": round(near, 6), "home": at_home, "raw": round(raw, 6)}
        return {
            "id": f"wd:{thing.qid}",
            "kind": sorted_as.kind,
            "category": sorted_as.category,
            "regions": where,
            "fame_parts": parts,
            "names": names,
        }

    def rows(pages: list[dict], qid: str, why: Dropped) -> list[dict]:
        return [
            {**{name: page[name] for name in DROPPED if name in page}, "qid": qid, **why._asdict()}
            for page in pages
        ]

    dropped = _others(state, fame.min_mobile_share)
    found: list[tuple[dict, list[dict]]] = []
    items = _items(state, READ | rule_properties(rules), fame.min_mobile_share)
    for qid, pages, stored, labels, aliases, descriptions, claims, qrank in items:
        if not stored:
            dropped += rows(pages, qid, Dropped("no-item", qid))
            continue
        by_property: dict[str, list[tuple[str, str, str]]] = {}
        for claim in claims or []:
            by_property.setdefault(claim["property"], []).append(
                (claim["value_type"], claim["value"], claim["rank"])
            )
        said = json.loads(descriptions or "{}")
        verdict = judge(
            ThingFacts(qid, json.loads(labels), json.loads(aliases), by_property, said), pages, qrank
        )
        if isinstance(verdict, Dropped):
            dropped += rows(pages, qid, verdict)
        else:
            found.append((verdict, pages))
    # The rounded score sorts, so the order can be checked against what the table holds.
    found.sort(key=lambda entry: (-entry[0]["fame_parts"]["raw"], entry[0]["id"]))
    cut = profile.things.keep if keep is None else keep
    for thing, pages in found[cut:]:
        dropped += rows(pages, thing["id"].removeprefix("wd:"), Dropped("below-cut"))
    kept = [thing for thing, _ in found[:cut]]
    things = [
        {**thing, "fame": round((len(kept) - place) / len(kept), 6)} for place, thing in enumerate(kept)
    ]
    return things, dropped


def build_things(
    state: State, profile: Profile, months: Sequence[str], keep: int | None = None
) -> dict[str, int]:
    """Stores the sorting as `things` and `dropped`. Counts the things kept and, by reason, the pages dropped."""
    things, dropped = sort_things(state, profile, months, keep)
    state.write("things", things, thing_columns(profile.audience.languages))
    state.write("dropped", dropped, DROPPED)
    return {"kept": len(things), **dict(sorted(Counter(row["reason"] for row in dropped).items()))}
