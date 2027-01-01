# trivium: architecture

What is built, on one page. [design.md](design.md) says why, and what comes next.

## The whole engine

trivium is a chain of commands over one folder of Parquet tables, the state. Each command reads some tables and writes others, so each can be run alone and run again. A profile, one YAML file, says who the audience is and what to keep. Every command reads it.

```mermaid
flowchart LR
  subgraph sources["Sources"]
    dumps["Page view dumps"]
    totals["Wikimedia's totals"]
    qrank["QRank"]
    wiki["Each wiki's API"]
    wikidata["Wikidata API"]
  end

  subgraph engine["trivium, over one state folder"]
    fame(["fame"])
    views[("pageviews<br/>qrank")]
    things(["things"])
    known[("things<br/>dropped")]
    pools(["pools"])
    filled[("pools")]
    release(["release<br/>checks first"])
    sample(["sample"])
    later["statements, questions<br/>designed, not built"]
  end

  folder["release-NNNN/<br/>for any app"]
  sheet["review-NNNN.md<br/>for a person"]

  dumps --> fame
  totals --> fame
  qrank --> fame
  fame --> views --> things
  wiki --> things
  wikidata --> things
  things --> known --> pools --> filled --> release --> folder
  known --> release
  known --> sample
  filled --> sample
  sample --> sheet
  known -.-> later

  classDef planned stroke-dasharray: 5 5
  class later planned
```

Rounded boxes are commands and cylinders are tables in the state.

| Source | Gives | Read by |
| --- | --- | --- |
| Page view dumps | The views of every page of every wiki, by device, one file a month. | [pageviews.py](../src/trivium/sources/pageviews.py) |
| Wikimedia's totals | A wiki's total views in a month. Each file read is checked against it. | [pageviews.py](../src/trivium/sources/pageviews.py) |
| QRank | The views of every Wikidata item across all wikis: what the world reads. | [qrank.py](../src/trivium/sources/qrank.py) |
| Each wiki's API | What a page ID is: its title, its namespace and its Wikidata item. | [wiki.py](../src/trivium/sources/wiki.py) |
| Wikidata API | An item's names and claims, and the items those claims point at. | [wikidata.py](../src/trivium/sources/wikidata.py) |

## Commands

`fame`, `things` and `run` take `--fixtures <folder>` to read their sources from files, not from the network.

| Command | What it does |
| --- | --- |
| `fame` | Loads each month of page views the state lacks, and the world ranking. |
| `things` | Takes each wiki's most-read pages, finds what each one is, and sorts them into things kept and pages dropped. |
| `pools` | Fills the profile's pools from the things. |
| `check` | Runs the checks a release must pass and prints the rows that fail. |
| `release` | Runs the same checks, then writes the next numbered release if anything changed. |
| `sample` | Writes the review sheet: what was kept, what was dropped and why. |
| `run` | Runs `fame`, `things`, `pools`, `release` and `sample` in order. |
| `schema` | Writes the JSON Schema of each shape in the contract. |
| `version` | Prints the version. |

## Inside `things`

One step picks the candidates, three fetch what is known of them, and one judges. Each fetching step keeps what it fetched, so a rerun fetches only what is new or has changed.

```mermaid
flowchart TD
  views[("pageviews")] --> pick["candidates<br/>each wiki's most-read pages"]
  pick -- candidates --> resolve["resolve_pages<br/>what each page is"]
  wiki["The wiki's API"] --> resolve
  resolve -- pages --> sync["sync_entities<br/>each item's names and claims"]
  wikidata["Wikidata API"] --> sync
  sync -- "entities, claims" --> follow["sync_refs<br/>what the claims point at"]
  wikidata --> follow
  follow -- refs --> build["build_things<br/>judges each candidate"]
  ranking[("qrank")] --> build
  build --> things[("things")]
  build --> dropped[("dropped")]
```

The label on an arrow is the table a step writes for the steps after it.

The first two questions are asked of a page. `build_things` then puts the pages of one item together, from every wiki, adds up their views, and asks the rest of the item. The first "no" drops it, and the reason is stored with each of its pages.

```mermaid
flowchart TD
  page(["a candidate page"]) --> article["build.py<br/>An article with an item?"]
  article -- no --> r1["missing-page<br/>not-article<br/>no-item"]
  article -- yes --> people["build.py<br/>Enough of its views<br/>from phones?"]
  people -- no --> r0["automated"]
  people -- yes --> kind["kinds.py<br/>A kind in a category<br/>the profile lists?"]
  kind -- no --> r2["internal<br/>unmapped-kind<br/>category-not-listed"]
  kind -- yes --> name["names.py<br/>A name in one of<br/>the profile's languages?"]
  name -- no --> r3["no-name"]
  name -- yes --> screen["screening.py<br/>Clear of every<br/>exclusion rule?"]
  screen -- no --> r4["excluded:rule"]
  screen -- yes --> cut["fame.py<br/>In the top things.keep<br/>by score?"]
  cut -- no --> r5["below-cut"]
  cut -- yes --> things[("things")]

  classDef reason stroke-dasharray: 3 3
  class r0,r1,r2,r3,r4,r5 reason
```

Dashed boxes are the reasons, as the `dropped` table stores them. A page with almost no views from phones is read by programs, not people.

The score is `log10(1 + median monthly views) + w_affinity × affinity + w_home × home`. Affinity is how much more the audience reads a thing than the world does. Home is whether the thing belongs to one of the profile's home countries. The things kept are ranked by the score, and a thing's `fame` is its place in that ranking: 1.0 for the best known, falling evenly to the last.

## State

One Parquet file per table, read and written with DuckDB. A write goes to a new file that then replaces the old one, so a run that dies leaves the last good table.

A table that an older version wrote can lack a column this one reads. Every command looks for such tables first and ends with one line that names them and what to delete. The next run builds what was deleted again. Only the release count, `releases` and `released_things`, is built by no run.

| Table | Written by | Read by | Holds |
| --- | --- | --- | --- |
| `pageviews/<wiki>/<month>` | `fame` | `things` | One wiki's most-viewed pages in one month: page ID, views, the views from phones, title. |
| `pageview_months` | `fame` | `fame`, `things`, `release` | Each wiki and month loaded: total views, pages seen, pages kept. |
| `qrank` | `fame` | `things` | QRank's views of every Wikidata item. |
| `qrank_meta` | `fame` | `fame`, `things` | When QRank was fetched, and its total. |
| `candidates` | `things` | `things`, `sample` | Each wiki's most-read pages, with their views month by month and the share from phones. |
| `pages` | `things` | `things`, `sample` | Title, namespace and Wikidata ID of each page asked about. |
| `entities` | `things` | `things` | Each item: revision, labels, aliases, descriptions, the languages held, the day last checked. |
| `claims` | `things` | `things` | The items' claims, one a row, with the first and last day each was seen. |
| `refs` | `things` | `things` | What is read of an item a claim points at: label, classes, country, ISO code, and what it is called in each language held. |
| `things` | `things` | `pools`, `check`, `release`, `sample` | What is kept: ID, kind, category, regions, fame and its parts, names. |
| `dropped` | `things` | `sample` | Every candidate page not kept, with the reason. |
| `runs` | `things` | none | A log: each run of the command, whether it finished, and its counts. |
| `pools/<name>` | `pools` | `check`, `release`, `sample` | One pool: item IDs and weights. |
| `releases` | `release` | `release`, `sample` | Each release: number, time, content hash, count. |
| `released_things` | `release` | `release` | The hash of each thing's row in the last release, to tell what changed. |

## Outputs

- `release-NNNN/` is what an app reads. The [README](../README.md) lists its files, and [contract.py](../src/trivium/contract.py) holds their shapes. A release is written whole or not at all, and never written over.
- `review-NNNN.md` is the review sheet. It is for reading, not for publishing.

Both are output forms: entry points of the group `trivium.outputs` in [pyproject.toml](../pyproject.toml). A form from another package is found the same way, but no command runs one yet.

## The reference run

[reference.yml](../.github/workflows/reference.yml) builds each profile in [profiles/](../profiles/) on GitHub Actions, a job for each, one at a time. [publish.py](../tools/publish.py) brings the state in and takes the results out.

```mermaid
flowchart LR
  kept[("state<br/>a draft release")] --> restore(["restore"])
  restore --> run(["trivium run"])
  run --> publish(["publish"])
  publish -- 1 --> kept
  publish -- 2 --> numbered["GitHub release<br/>profile-NNNN"]
  publish -- 3 --> latest["Hugging Face dataset<br/>profile/latest/"]
  publish -- 4 --> log["releases.log"]
```

The numbers are the order. A kept state holds the tables, the last release folder and every folder GitHub has no release of, so step 1 is the one that counts: when a later step fails, the next run restores the folders and finishes the job, down to the lines the log lacks. When the build fails, nothing is kept and nothing is published, so the next run starts from the last kept state. A release number that GitHub holds with other content stops the run before step 1. So does a `state` release that is no longer a draft: a state lists the pages that were dropped, and only a draft keeps it to those who can write to the repo.

## The explorer's site

[examples/explorer/](../examples/explorer/) is a static page that shows a release in a browser. [explorer.yml](../.github/workflows/explorer.yml) publishes it to GitHub Pages, at https://mabosaimi.github.io/trivium/, with the newest release of each profile beside it.

```mermaid
flowchart LR
  run(["reference run<br/>ends well on main"]) -. then .-> site(["site.py"])
  hand(["started by hand"]) -.-> site
  page["examples/explorer/"] --> site
  numbered["GitHub releases<br/>profile-NNNN"] --> site
  site --> pages["GitHub Pages<br/>the page<br/>releases/profile/"]
```

It is a workflow of its own that starts when the reference run has ended, so nothing in it can fail that run or make it wait. [site.py](../tools/site.py) reads GitHub and changes nothing there. A profile with no release yet is left out, and the page goes on without it. When a profile's build fails the run has not ended well, so the site keeps the releases it had until the next run, or until it is started by hand.

The page reads `manifest.json`, `things.jsonl.gz`, `changes.json`, `credits.json` and the pools' `.jsonl.gz` files, by a relative address, and folds what a visitor types as [text.py](../src/trivium/things/text.py) does. The whole release folder is copied all the same, so the site is also a plain copy of each newest release.

## Code

Under [src/trivium/](../src/trivium/):

- [cli.py](../src/trivium/cli.py): the commands. A failed one ends with one line, not a traceback.
- [profile.py](../src/trivium/profile.py): the profile's shape and defaults.
- [state.py](../src/trivium/state.py): the state folder: read a table, write one, merge rows into one.
- [tables.py](../src/trivium/tables.py): the columns of every table, and the refusal of a state that an older version wrote.
- [http.py](../src/trivium/http.py): the one client every source uses: a pace, retries, a token kept to Wikimedia's hosts, and a line in the log for each minute a source makes the run wait.
- [fixtures.py](../src/trivium/fixtures.py): answers for every source from a folder of files, for `--fixtures`.
- `sources/`
  - [pageviews.py](../src/trivium/sources/pageviews.py): reads a month's file as it downloads, stops after the last wiki asked for, and adds the rows up on disk, a piece at a time, since a big wiki's pages do not fit in memory.
  - [qrank.py](../src/trivium/sources/qrank.py): downloads QRank again when the stored copy is a month old.
  - [wiki.py](../src/trivium/sources/wiki.py): asks a wiki about the pages it has not resolved in the last month.
  - [wikidata.py](../src/trivium/sources/wikidata.py): fetches an item again only when its revision moved, and keeps the history of its claims.
- `things/`
  - [build.py](../src/trivium/things/build.py): picks the candidates and judges them.
  - [facts.py](../src/trivium/things/facts.py): an item, and the items its claims point at with what each is called, as the judging reads them.
  - [kinds.py](../src/trivium/things/kinds.py): an item's kind and category, by the rows of [kinds.yaml](../src/trivium/data/kinds.yaml). A person's comes from the occupations, and the description says which of them the person is known for.
  - [text.py](../src/trivium/things/text.py): folds a text to plain words, so that names and keywords match however they are typed.
  - [names.py](../src/trivium/things/names.py): the name in each language and the spellings to accept.
  - [screening.py](../src/trivium/things/screening.py): the exclusion rules: the built-in ones in [exclusions.yaml](../src/trivium/data/exclusions.yaml) and the profile's own.
  - [fame.py](../src/trivium/things/fame.py): the score.
- [pools.py](../src/trivium/pools.py): fills a pool by its purpose. The built-in purposes are in [purposes.yaml](../src/trivium/data/purposes.yaml).
- [checks.py](../src/trivium/checks.py): runs each SQL file in [checks/things/](../src/trivium/checks/things/). A check passes when it returns no rows.
- `outputs/`
  - [\_\_init\_\_.py](../src/trivium/outputs/__init__.py): finds the output forms installed.
  - [release.py](../src/trivium/outputs/release.py): writes the release folder.
  - [review.py](../src/trivium/outputs/review.py): writes the review sheet.
- [contract.py](../src/trivium/contract.py): the shapes an app reads. Their JSON Schemas are in [docs/contract/](contract/).
- [\_\_init\_\_.py](../src/trivium/__init__.py): the version.

Around it:

- [profiles/](../profiles/): the reference profiles.
- [fixtures/](../fixtures/): a small frozen sample of every source, built by [make_fixture.py](../tools/make_fixture.py) from [world.yaml](../fixtures/world.yaml). The tests run on it.
- [examples/quiz-cli/](../examples/quiz-cli/): a quiz in the terminal that reads a release with the standard library alone.
- [examples/explorer/](../examples/explorer/): a page in the browser that reads a release with no package and no build step: search, a thing's place and score, what a release changed, and one game.
- [tools/check.sh](../tools/check.sh): format, lint, two guards and the tests. [CI](../.github/workflows/ci.yml) runs the same script. It needs Node, for the explorer's tests.
- [tools/publish.py](../tools/publish.py): keeps the state between reference runs and publishes what a run built.
- [tools/site.py](../tools/site.py): gathers the explorer's site: the page, and the newest release of each profile.
- [tools/sorting.py](../tools/sorting.py): sorts what a state holds again, with no network and no table written, and lists what a change to a rule moved.
- [docs/dataset-card.md](dataset-card.md): the front page of the Hugging Face dataset.

## Not built

Statements and questions, layers 2 and 3 ([design.md](design.md) §7 to §9). Each is to add its files and its pools to the same release.

## Keeping this page true

[tests/test_docs.py](../tests/test_docs.py) fails when a module is missing from Code, when Commands is not the list of commands, when State leaves a table out or puts it under the wrong command, and when a link in any doc is dead. It holds the dataset card too: to a release's files, a thing's fields, the credits and the profiles the reference run builds. [tests/test_tables.py](../tests/test_tables.py) holds what State says of a table an older version wrote: for each table, the line names it, and a run after the deleting builds the same things. Nothing checks the diagrams: change them in the commit that changes what they show.

What this page says of the explorer is held by [tests/test_explorer.py](../tests/test_explorer.py), which runs the page's own modules under Node: its folding is the engine's for every name of the sample, and it asks for no file a release lacks and reads no field the contract does not name. [tests/test_site.py](../tests/test_site.py) holds the site to the newest release of each profile, the page's list of folders to the profiles there are, and the explorer's workflow to the reference run's name. What the page draws is seen only in a browser.
