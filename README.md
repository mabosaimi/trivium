# trivium

trivium builds the list of things an audience knows: people, places, clubs, films and more, ranked by how much that audience reads about them. The ranking comes from Wikimedia's monthly page views, and the names, kinds and countries come from Wikidata. Each build is checked and published as a numbered release that any app can read as plain files.

Two lists are built here, for readers of Arabic Wikipedia and of English Wikipedia. They are a [dataset on Hugging Face](https://huggingface.co/datasets/mabosaimi/trivium) and the [releases](https://github.com/mabosaimi/trivium/releases) of this repo, and the [explorer](https://mabosaimi.github.io/trivium/) shows both in a browser.

Early. [docs/architecture.md](docs/architecture.md) maps what is built, and [docs/design.md](docs/design.md) says why.

## Three layers

1. **Things:** what the audience knows, with a name in each language, a kind, a category and a fame score. This layer exists today.
2. **Statements:** checked facts about those things, each traced to its source. Not built yet.
3. **Questions:** statements turned into questions with provably wrong options. Not built yet.

Each layer is published and usable alone.

## Try it in ten seconds

A small frozen sample of every source is checked in, so the whole pipeline runs with no network. It needs [uv](https://docs.astral.sh/uv/), which brings the Python and the packages:

```
uv run trivium run --profile fixtures/profile-ar.yaml --state state --out out --fixtures fixtures --now 2026-12-24
```

It loads three months of page views, names and sorts the most-read pages, screens them, fills a pool, runs the checks and writes `out/release-0001/` and a review sheet, `out/review-0001.md`. Run it again and it says `unchanged since release 0001`.

Without `--fixtures` the same command reads the live sources. A first real build downloads a year of page views and takes hours at the pace Wikimedia allows a client with no contact address.

## Running it live

- `TRIVIUM_CONTACT` (or `--contact`) puts an https:// address in the User-Agent. Wikimedia then allows 200 requests a minute, against 10 without, and a full build takes about an hour and a quarter in place of seven hours.
- `WIKIMEDIA_TOKEN` is sent to Wikimedia's hosts only, for larger runs.
- A line such as `waited 75 s for www.wikidata.org: maxlag` means the source told the run to slow down, or did not answer. The run carries on by itself.
- `TRIVIUM_DUMPS` (or `--dumps`) reads the page view files from a mirror of dumps.wikimedia.org. A month is stored only when its views come to within half a percent of the total Wikimedia publishes, wherever the file came from. A mirror may cut off a reader that falls behind, as on a busy machine: run again, the months already stored are kept.
- One state folder per profile. The state carries the release numbers, so two profiles in one folder share a count.
- A state that an older version wrote is refused with one line that names the tables to delete. The next run builds them again.
- The review sheet beside the releases lists the most-read pages that were dropped, adult titles among them. It is for reading, not for publishing.
- How much of a monthly file is read depends on the wiki: a year of Arabic Wikipedia is 0.7 GB of download, a year of English 25 GB.
- `--now` builds as of an earlier day. The monthly files name their pages from December 2015 on, and an older month is refused.

## What a release holds

```
release-0001/
  manifest.json            release number, format version, counts, pools
  things.parquet           the things, best known first
  things.jsonl.gz          the same rows as JSON Lines
  pools/<name>.parquet     one pool: item IDs and weights
  pools/<name>.jsonl.gz    the same rows as JSON Lines
  credits.json             sources and licences
  changes.json             IDs added, changed and removed since the last release
```

The files are described in [docs/design.md](docs/design.md) §11, and their JSON Schemas are in [docs/contract/](docs/contract/). [examples/quiz-cli/](examples/quiz-cli/) reads a release with Python's standard library alone, and [examples/explorer/](examples/explorer/) reads one in a browser with no package and no build step.

## The reference run

[reference.yml](.github/workflows/reference.yml) builds each profile in [profiles/](profiles/) on GitHub Actions and publishes what changed. It runs every Monday, and can be started by hand.

- A build that changed anything becomes a GitHub release, `reference-ar-0001` and on, never edited, and a line in `releases.log`.
- The newest release of each profile is copied to a Hugging Face dataset as `<profile>/latest/`, when the repo has the variable `HF_DATASET` and the secret `HF_TOKEN`. [docs/dataset-card.md](docs/dataset-card.md) becomes the dataset's front page. Here that is [mabosaimi/trivium](https://huggingface.co/datasets/mabosaimi/trivium).
- The state is kept between runs in a draft release named `state`, so a run fetches only what is new. It lists the pages that were dropped, so a run stops if that release is ever published.
- A review sheet is not published. To read one, bring the kept state down into a clone you can push from, then write the sheet from it: `uv run python tools/publish.py restore reference-ar` and `uv run trivium sample --profile profiles/reference-ar.yaml --state state/reference-ar --out out/reference-ar`.

[tools/publish.py](tools/publish.py) keeps the state and publishes, and says how the next run finishes one that stopped halfway.

When a run on `main` ends well, [explorer.yml](.github/workflows/explorer.yml) puts the [explorer](examples/explorer/) on GitHub Pages with the newest release of each profile, which [tools/site.py](tools/site.py) gathers. It is a run of its own and can be started by hand: nothing in it can fail the reference run or make it wait.

## Measured

From the first real builds, December 2026, each a trial of 2,000 candidate pages with 800 kept ([Arabic](docs/reviews/2026-12-things-ar.md), [English](docs/reviews/2026-12-things-en.md)):

- Twelve months of page views, of about 48 GB: 736 MB read for Arabic Wikipedia in 39 minutes, 24.7 GB for English in 91 minutes from a mirror. Every month equals Wikimedia's own total.
- 2,000 candidate pages to a things table: 23 to 26 minutes with no account. A rebuild after a rule change fetches nothing.
- Of the Arabic pages' views, 47% are kept things, 24% fall below the cut of 800, 10% are kinds not mapped, 15% are not things at all, and 4% are screened out.
- A full Arabic build, 60,000 candidates and 20,000 kept: 7 hours with no account and 403 MB of state. 61% of the views are kept things and 15% are kinds not mapped ([what it showed](docs/reviews/2026-12-things-ar.md#the-full-build)).
- Of the English pages' views, 35% are kept things, 23% fall below the cut, 4% are kinds not mapped, 36% are not things at all (the main page is 30%), 1% is read by programs, and 1% is screened out.
- A full English build with a contact address: 68 minutes for all but the first 13,000 pages, so about an hour and a quarter from nothing, and 455 MB of state. Pages come at 145 requests a minute and items at 25, as fast as Wikidata answers. 54% of the views are kept things and 11% are kinds not mapped ([what it showed](docs/reviews/2026-12-things-en.md#the-full-build)).
- Against the one public record of quiz answers found, views and right answers rise together: +0.14 over all its pages, +0.38 for people, and more with views from ten years back ([a first look](docs/reviews/2026-12-fame-vs-answers.md)).

## Working on it

[tools/check.sh](tools/check.sh) formats, lints and runs the tests. Beside uv it needs Node 18 or newer, with nothing installed: the explorer's tests run the page's own modules under it. [tools/sorting.py](tools/sorting.py) shows what a change to a rule or a profile moves in a state you have built, without fetching anything. [AGENTS.md](AGENTS.md) has the rules for changes.

## Licence

[MIT](LICENSE). A release's `credits.json` lists the sources of its data and their licences.
