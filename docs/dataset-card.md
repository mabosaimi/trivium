---
license: mit
pretty_name: trivium
language:
- ar
- en
tags:
- wikidata
- wikipedia
- pageviews
configs:
- config_name: reference-ar
  data_files: reference-ar/latest/things.parquet
- config_name: reference-en
  data_files: reference-en/latest/things.parquet
---

# trivium

The things an audience knows: people, places, clubs, films and more, ranked by how much that audience reads about them. Built by [trivium](https://github.com/mabosaimi/trivium) from Wikimedia's monthly page views and Wikidata.

Early. This is the first of three layers: statements and questions are designed, not built. A field may still change, and `manifest.json` carries the format number an app should check.

## Profiles

One folder for each audience, holding its newest release: the 20,000 best known things among its wiki's 60,000 most-read pages. It is built again every Monday, and `manifest.json` says when and from which months.

| Folder | Audience |
| --- | --- |
| `reference-ar/latest/` | Readers of Arabic Wikipedia. A thing from an Arab country ranks a little higher. |
| `reference-en/latest/` | Readers of English Wikipedia. |

Every release is also kept under its number, never edited, as a GitHub release of the engine's repo: `reference-ar-0001` and on.

The [explorer](https://mabosaimi.github.io/trivium/) shows both lists in a browser.

## Read it

The ten best known to Arabic readers, with DuckDB:

```sql
select names.ar.name, kind, fame
from 'hf://datasets/mabosaimi/trivium/reference-ar/latest/things.parquet'
order by fame desc
limit 10;
```

## Files

| File | Holds |
| --- | --- |
| `things.parquet` | The things, best known first. |
| `things.jsonl.gz` | The same rows as JSON Lines. |
| `pools/<name>.parquet` | One pool: a pick of things for a purpose, as IDs and weights. |
| `pools/<name>.jsonl.gz` | The same rows as JSON Lines. |
| `manifest.json` | Release number, format, the months of page views behind it, counts and a hash of the content. |
| `credits.json` | Sources and licences. |
| `changes.json` | IDs added, changed and removed since the release before. |

The pool `names` holds the 2,000 best known, each with its fame as the weight to draw by.

`fame` is a place in the ranking, so one thing that comes in moves every thing below it, and `changes.json` then lists most IDs as changed.

## A thing

| Field | Holds |
| --- | --- |
| `id` | The source and the ID there: `wd:Q42` is Wikidata's Q42. |
| `kind` | What it is: `footballer`, `country`, `film`. |
| `category` | The wider group: `football`, `geography`, `film-tv`. |
| `regions` | ISO codes of the countries it belongs to. |
| `fame` | 1.0 for the best known, falling evenly to the last. |
| `fame_parts` | What the ranking was made from: `views`, `affinity`, `home` and `raw`. |
| `names` | For each language, the `name` and the other spellings to `accept`. |

The categories are `geography`, `history`, `politics`, `religion`, `sport`, `football`, `film-tv`, `music`, `celebrities`, `anime-games`, `tech-business`, `vehicles`, `weapons`, `science`, `arts`, `food` and `crime`. An app takes the ones it wants.

A person has one kind: what they are known for. Most have several occupations on Wikidata, and the one its description of them names first decides, so a singer who also acts is a `musician`.

A thing has a name only in its profile's languages. A name is never borrowed from another language.

A name is not unique. A few hundred in each list are shared: a film and the book behind it, or the interior ministries of several countries. `kind` and `regions` tell them apart.

## Fame

`raw = log10(1 + views) + w_affinity × affinity + w_home × home`

- `views`: the median of the thing's monthly views over the months read, so a month in the news does not count as fame. Wikimedia's count of human readers.
- `affinity`: how much more the audience reads the thing than the world does, in doublings, held between -3 and 3. What the world reads is QRank's figure.
- `home`: whether the thing belongs to one of the profile's home countries.

The two weights are the profile's. Things are ranked by `raw`, and `fame` is a thing's place in that ranking.

## What is left out

Pages that are not things, pages that programs read and people do not, kinds that no category covers, things with no name in the language, and adult topics. A thing read almost only on phones is left out too, since an adult search often lands on such a page: at 95% of its views in the English profile, and in the Arabic one at 97%, or 98% for a thing of the home countries. Some real things go with it. The screening reads what Wikidata says a thing is, so it misses what Wikidata does not say. Report what slipped through at the [engine's repo](https://github.com/mabosaimi/trivium/issues).

## Sources

| Source | Licence | Gives |
| --- | --- | --- |
| Wikidata | CC0-1.0 | What a thing is, its countries and its other names. |
| Wikimedia page views | CC0-1.0 | How much each page is read. |
| QRank | CC0-1.0 | How much the world reads each thing. |
| Wikipedia page titles | titles only, no article text | The name of a thing. |

`credits.json` in each release carries the same list with links.
