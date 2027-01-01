# trivium: design

**Status:** step 1a (§14) is built, and its reference run publishes every Monday. The rest is designed, not built. Figures marked "measured" were taken from the real sources. [architecture.md](architecture.md) maps what is built.

## 1. What this is and why

trivium, called the engine below, is an open-source data pipeline. For a chosen audience it builds three layers from open sources, and each layer is useful without the ones above it:

1. **Things** the audience knows: people, places, clubs, films. They are ranked by how well known they are to that audience and sorted into categories.
2. **Statements:** checked facts about those things, worded in the audience's language, each traced to its source.
3. **Questions** made from those statements in many formats, with wrong answers that are provably wrong and with scores for fame, surprise and difficulty.

It publishes all three as numbered releases, and it improves from counts of how real people answer.

**The gap.** Trivia and party games need a steady supply of questions people enjoy. What exists (§17) falls short in three ways:
- Open question banks are small, mostly English, and written like exams.
- Questions generated from open data are easy to make by the million, and almost all of them are dull: "What is the capital of X?" a thousand times over.
- Very little of it is in Arabic.

**Who it is for.** Nothing in the three layers is about one app, or about games only:
- a guessing or word game needs only the things;
- a bluffing game, a did-you-know card or a flashcard needs a statement;
- a quiz, a study tool or a test of a language model needs questions.

The project does not guess at users. The reference dataset is public from the first release (§12), and what gets built beyond the build order (§14) follows what someone asks for. Each existing project found serves one use: tests for language models, or exercises for teachers, or one game (§17).

**The bet.** A question is fun when the group knows the things in it, when the answer surprises them, and when they can argue before answering. So the engine:
1. starts from what a given audience actually knows (fame);
2. prefers facts where the obvious guess is wrong (surprise);
3. asks in formats that make a table argue (closest number, which is more, and others);
4. measures real answers and feeds them back.

The first three have to work on their own. The fourth needs more answers than a new app has, so it is built when the data exists (§9, §14).

This bet is unproven. It is checked as the build goes, on each step's review sheet (§12), and then by real votes and reports once questions are in an app (§9). The build order limits the risk: the first two layers are useful whether or not the bet holds (§14). The bet is about the first purpose, play. The layers and the checks under it hold whatever the purpose.

**Why a pipeline.** People who did not build the data have to be able to trust it. That takes repeatable runs, a clear trail from every question back to its source, data tests that block bad output, and published quality numbers. So the engine is a pipeline with numbered releases, not a script inside one app.

## 2. Goals, non-goals, anti-goals

**Goals**
- Questions that aren't dry: about things the audience knows, with answers that surprise, in formats that start an argument.
- Useful at every layer. Things, statements and questions are each published, documented and usable alone.
- No routine effort from anyone. Scheduled runs build, check and publish by themselves, with nothing to approve.
- General. Anyone points the engine at their own audience, sources and settings and gets their own dataset. Nothing about any one app, or about games, lives in the engine's code.
- Plug-in languages. Arabic and English are built in; others are added as packs. The things layer needs no pack at all.
- Works with no AI at all. AI is optional.
- Real sources. Every question traces back to a fact, and every fact to its source and licence.
- A read-only public dataset, built only by the project's own runs.
- Cheap to run: a laptop or a free CI runner, with no server and no paid service required.
- Repeatable: the same inputs and settings give the same release.

**Non-goals**
- Accepting questions submitted by anyone.
- A hosted service. The engine is a library and a command-line tool.
- Prompts with no factual answer ("who here is most likely to…", "would you rather…"). The engine deals in facts.
- Turning anyone's documents into questions with AI. Other tools do that (§17). The engine starts from sourced, structured facts; its one prose source is Wikipedia's "Did you know" lines (§7).
- Delivering or grading tests. The engine makes the material; an app asks it.
- Outputs for users nobody has met. The plug-in points exist (§9, §11). A new output form or purpose is built when someone will use it.

**Anti-goals: failure even if it technically works**
- Invented facts. AI may reword or check a sourced fact. It never supplies one.
- A wrong answer key reaching people.
- A topic the profile ruled out (adult content, for example) slipping through.
- Anyone outside being able to taint the published dataset.
- A pipeline that needs babysitting.
- One app getting private hooks into the engine that others can't use.

## 3. Words used here

- **Thing:** anything a question can be about (a person, a city, a film, a club). Its ID names its source: `wd:Q42` for a Wikidata item, a table file's own ID for a thing outside Wikidata.
- **Type:** what Wikidata says a thing is: a class it is an instance or a subclass of, or an occupation. A thing has one kind, which the engine chose, and as many types as Wikidata gives it.
- **Fact:** one sourced statement about a thing, kept language-neutral.
- **Tie:** a fact whose value is another thing. Things and their ties make a graph.
- **Pattern:** one kind of fact and how to say it: the kind of thing, the property, how complete the data is, and the wording.
- **Statement:** a pattern applied to a fact in one language, with the answer marked. "The capital of Australia is [Canberra]."
- **Format:** a way of asking (multiple choice, closest number, and so on). Each format is a rule that turns one or more statements into a question.
- **Recipe:** one pattern in one format. It is the unit the engine learns about.
- **Question:** a recipe applied to one fact or several, in one language.
- **Layer:** things, statements or questions.
- **Fact group:** statements and questions that would give each other away, such as the same fact in two wordings or two formats.
- **Audience:** who it is for: their languages and home countries.
- **Profile:** one user's config file: its audience, sources, categories, pools, tone, exclusions, score settings and AI settings.
- **Pool:** a named selection from one layer for one purpose, such as "the best 3,000 questions for a party" or "the 2,000 best-known names".
- **Release:** a numbered, complete set of files an app loads.
- **Run:** one execution of the pipeline, start to finish.
- **App:** whatever uses a release: a game, a quiz tool, a study deck, a test harness.
- **Session:** one sitting of an app with one group or one person, start to finish.
- **Answers:** counts of how a question was answered, sent back by an app.

## 4. Alternatives and trade-offs

**The stack.**

| | Approach | Trade-off |
|---|---|---|
| **A (chosen)** | **Python with standard data tools, run on a laptop or on GitHub Actions** | The stack data-engineering work uses, with the best tools for language and statistics, and anyone can run it. Cost: an app written in another language cannot import it. Apps and the engine meet only through files (§11), so this costs little. |
| B | TypeScript | The language of most web apps that would load a release. Thinner data and language tooling, so more is built by hand. |
| C | Google Cloud (BigQuery, scheduled jobs, Gemini) | Polished and scalable. Costs money once free credits run out, and works against "anyone runs it on a laptop". |

**The scope.**

| | Approach | Trade-off |
|---|---|---|
| A | Questions for trivia games only | Smallest. But the engine builds things and statements on its way to a question and would throw their value away. An app that needs only names or statements would get nothing. |
| **B (chosen)** | **Three layers, each published and usable alone, plus three plug-in points: pools, output forms and answer feeds. Built only as far as a real user needs.** | Small extra cost: names in the contract, pool definitions, and wording that is shared across formats. Field names are costly to change once a public dataset exists, so all three layers are in the contract from the first release. |
| C | A general platform from the start, with outputs for classrooms, flashcards and model tests | The most useful on paper. In practice it serves several audiences with no user each, and takes attention from the bet. |

What B means for the rest of this doc:
- Things and statements are published layers (§1, §11).
- Wording is written once per pattern and shared by every format (§8).
- A profile defines several named pools, each with a purpose (§9).
- The contract says "app", "answers" and "session", never "game". An answer feed says who answered: people or a model (§11).
- The core is built one layer at a time, and each layer ends in a release (§14).
- A panel of models can answer every question as one more check (§8, §10).

**Choices within stack A.**

| Topic | Alternative | This design | Why |
|---|---|---|---|
| Where a run starts | Fetch facts by kind of thing, then filter by fame | Start from the things the audience knows, then fetch facts about those | The workload stays small (tens of thousands of things, fetched by ID). It also avoids heavy use of Wikidata's query service, which has a 60-second limit and is moving to a new backend during 2026-27. |
| Fame | Page-view API per article, plus a global ranking | 12 months of page-view dumps per language, plus two audience signals (§6) | The engine needs whole-wiki rankings, and raw top lists turned out to be full of adult topics and news spikes. No country-level data is published for some countries, Saudi Arabia among them. |
| Wrong answers | "Checked against the facts" | Must be provably wrong (§8) | In Wikidata, a statement that is missing is not a statement that is false. |
| Surprise | Rarity alone ("only 3 of 195…") | "The obvious guess is wrong", plus rarity with a coverage guard (§9) | In incomplete data, rarity often measures what nobody entered. |
| Difficulty | Chess-style (Elo) ratings, or py-irt | One small model refitted on every run, which learns across similar questions (§9) | Runs are weekly batches, so a streaming method buys nothing. Answers will be thin per question. py-irt needs PyTorch. |
| Answer data | One record per answer, with player and group IDs | One record per question shown, counts only (§11) | It is enough for every score, and nothing personal leaves the app. |
| Trying new questions | The app reserves a share of its draws for them | Built into each question's weight in the release | Apps stay simple. |
| Arabic grammar | CAMeL Tools throughout | Wording files with written variants, plus small tables; CAMeL Tools optional | CAMeL Tools needs Rust, CMake and Boost to install. Choosing among written variants covers most agreement. |
| AI library | LiteLLM | A small client for OpenAI-compatible endpoints, as an optional extra | LiteLLM's PyPI package was compromised in 2026, and the providers in question all offer the same simple protocol. |
| First use of AI | Turning prose "hooks" into questions | Polishing the wording of questions that templates made | It attacks "dry" directly and is the lowest-risk way to write with AI: the answer and the options are never touched. |
| Vandalism guard | "Unchanged at the source for 30 days" | Unchanged in the engine's own snapshots for N days | Wikidata doesn't expose when a single statement last changed. The engine's own history does. |
| Store | One DuckDB file | A folder of Parquet tables, queried with DuckDB | Plain files survive between CI runs, anyone can inspect them, and a release is a subset of them. |
| Scheduler | Dagster | None in the core. Stages are commands; a run report shows where everything came from | A second way to run the same pipeline tends to rot. |
| Release files | Parquet and JSON | Parquet and JSON Lines, with a format version, a credits file and a list of changes | An app can refuse a release it doesn't understand, and see what changed. |
| Learning from answers | A fixed step in the build order | Counts are collected from step 1; the model is built when there is enough data | A new app produces far too few answers at first (§9). |
| Sources | Wikipedia lists and statistics portals only | World Bank and Our World in Data early; regional lists from categories and country-scoped queries; Mintaka | Clean, comparable numbers for the number formats; a human-written question set that includes Arabic. |
| Dependencies | A lockfile alone | A lockfile plus a release-age cooldown | A compromised release is usually pulled within days. The cooldown waits that out. |
| Scheduled runs | A plain weekly workflow | Weekly, publishing all-or-nothing, with a keepalive | GitHub switches off scheduled workflows in public repos after 60 days without activity. |

## 5. The flow

```
 audience        things            facts            statements          questions           release
 (from the  ──►  the audience ──►  sourced     ──►  patterns ×     ──►  formats applied ──► named pools of
  profile)       knows (fame)      facts about      wording ×           to statements;      things, statements
                                   those things     language packs      checks and scores   and questions
                 └─ layer 1 ─┘                      └─ layer 2 ─┘       └─ layer 3 ─┘       (Parquet · JSON Lines)
                                                                              ▲
                                     counts of real answers (optional) ───────┘
```

A **profile** drives everything. Illustrative only:

```yaml
audience:
  languages: [ar]
  wikis: [ar.wikipedia]          # whose readers stand for this audience
  home: [SA, AE, KW, QA, BH, OM]
categories: [geography, history, science, sport, film-tv, music]
exclude: [adult]
wording: { tone: plain }
pools:
  quiz:  { layer: questions,  purpose: play,  formats: [choice, typed, closest, versus], size: 3000 }
  bluff: { layer: statements, purpose: stump, size: 300 }
  names: { layer: things,     purpose: known, size: 2000 }
ai: { enabled: false }
```

## 6. Things: audience and fame

This section is the first layer. It needs no language pack: names come from the wiki's own titles and from Wikidata's labels, and screening works on kinds of thing. The one built-in rule made of words, `adult-words`, is there for the languages the engine has a list for, Arabic and English so far. So the layer can be built for any language that has a Wikipedia.

**Fame** answers one question: will this group have heard of it? Per thing, it combines:

1. **Readership.** Views of the thing's article on the audience's Wikipedias over the last 12 months, human traffic only. The source is Wikimedia's monthly page-view dump: one file of about 4 GB a month covering every wiki, in the public domain. The engine uses monthly medians, not totals, so a week in the news doesn't make someone famous.
2. **Affinity.** How much more this audience reads about the thing than the world does: its share of views on the audience's wikis against its share globally. This lifts an Arab singer above a globally bigger name the audience doesn't follow.
3. **Home boost.** Things tied to the audience's home countries in Wikidata (country, citizenship, country of origin, league).
4. **Per-country readership, where it exists.** Wikimedia publishes daily page views per country with privacy noise added. Coverage is uneven: on the day we sampled (2026-12-14) it had no rows for Saudi Arabia, 6 for the UAE and 35 for Kuwait, because some countries are withheld or held to a high threshold. So it is an optional extra, never the base.
5. **Global fallback.** QRank, a public-domain ranking of all Wikidata items, for languages with too little traffic of their own.

Later, real answers correct fame. How often people get questions about a kind of thing right, and how often a name is guessed in a guessing game, show what this audience actually knows (§9).

A profile should name wikis whose readers are mostly its audience. A wiki read all over the world says little about one country.

The two weights are the profile's. A wiki read almost only by its audience already measures what that audience reads, so affinity and the home boost should weigh little there. Both reference profiles set affinity to 0.05, and the Arabic one sets the home boost to 0.15, against defaults of 0.25 and 0.5 (`docs/reviews/`).

**Views that are not people's.** The dump leaves out the crawlers that name themselves. Other programs still read pages, and they read from servers, so a page they read has almost no views from phones. Among the 2,000 most-read English pages over the twelve months to November 2026, half of the articles had 76% or more of their views from the mobile site and the apps, and nine had under 5%: monitoring products, markup formats, a chemical compound. The reader keeps each page's views from phones beside its total. A page whose share from phones is under `fame.min_mobile_share`, 0.05 unless the profile sets it, is dropped as `automated` and adds nothing to its thing. The share is taken in the month the page's views are taken from, so a real page that programs read hard in fewer than half of the months is kept. Wikipedia's weekly Top 25 Report leaves pages out by the same figure. The floor is low on purpose. Of the 60,000 most-read English pages, 35 fall under it. From 5% to 15% there are 116, and most are pages people read at a desk: file formats, statistics, standards. A page that programs read and that still passes, like a village in Kentucky at 10%, is named in the profile by hand. The other end has no bar in the engine: what a high share means depends on the wiki. A page read almost only on phones is often one an adult search lands on. Of the 60,000 most-read English pages 65 have 95% or more, a broadcaster and a phone among them. On Arabic Wikipedia, where half of the top articles have 91% or more, well-known Arab actors sit at 96% and 97%. So a profile sets its own bar, as an exclusion rule on the share (below). The English reference profile drops a thing at 95%, and the Arabic one at 97%, or at 98% when the thing is of the home countries. No bar splits the bait from real pages: it takes some real things, leaves the bait under it, and a page near it can cross when a month comes in. The review sheet lists the kept things with the largest share, for a person to read.

**Screening.** Raw popularity is not a list of good subjects. The most-read Arabic Wikipedia articles in November 2026 were heavy with adult topics, a school portal, and people in that month's news. A thing is used only if:
- its kind maps to one of the profile's categories (below);
- no exclusion rule in the profile matches it (rules name kinds, topics, keywords or single items, and one can set a bar on the share of the thing's views that came from phones, for every thing or only for those from outside the home countries. A rule reads every claim that is not deprecated, where a kind reads the best rank alone: a second occupation is still held. Keywords can be listed by language, and a profile then gets the lists of its languages. One that names classes can except some of them, and any rule can name items it lets through: a word takes a Super Bowl numbered XXX too. A keyword is looked for, as whole words, in the thing's names, its labels and the titles of its pages. In another accepted spelling it takes that spelling and leaves the thing: the London Olympics are also the Games of the XXX Olympiad. The built-in profiles exclude adult content);
- it has a name in the language being built. The engine does not fall back to another language's name.

**Building the candidate set.**
1. From the dumps, rank each wiki's pages by their median month. Keep the top pages, a few times N of them. Views are added up per page ID, not per title. Measured on 2026-12-24: the dump logs a view that came through a redirect under the redirect's title but the target's page ID, so grouping by page ID folds spelling variants into one page. Of the 3,000 most-read Arabic pages in November 2026, 2,637 had more than one title.
2. Ask each wiki's own API what those page IDs are. The reply gives the page's current title, its namespace and its Wikidata ID. Pages outside the article namespace are dropped here. (Looking titles up in Wikidata does not work: a redirect's title finds nothing there, and the most-viewed title of a page is sometimes a redirect.)
3. Fetch those items from Wikidata by ID.
4. Screen them, then score what is left with affinity (measured against QRank's global figures) and the home boost.
5. Keep the top N. The profile sets N, in the tens of thousands.

Everything downstream works on this set. Wrong options are drawn from it too, because a wrong option nobody has heard of gives itself away.

A first build reads twelve monthly files. Each file is about 4 GB and, as measured, sorted by wiki, so the engine reads only as far as the last wiki it needs and then stops. Measured on the November 2026 file: Arabic Wikipedia's rows end 59 MB into the 3.9 GB file, and reading them took about a minute on a laptop. A wiki later in that order costs more of the file. English Wikipedia's rows end 1.76 GB in, and 1.5 to 2.9 GB in over the twelve months: 24.7 GB of the 48 in all, read in an hour and a half from a mirror. The sort order is not documented, so every month is checked: the views the engine added up for a wiki must match the monthly total Wikimedia publishes for it. For Arabic Wikipedia in November 2026 the two were exactly equal: 84,272,217 views. A line break in a page's title cuts its row in two, and the second half reads like a row of some other wiki: the file for June 2016 has one among Arabic Wikipedia's rows. The reader leaves that half out. Before December 2015 the files name no row's page, and such a month is refused. After the first build it is one file a month, and the monthly table is kept in the state.

**Categories.**
- Each profile has a short fixed list of its own.
- A mapping table, kept as data so a profile can extend it, maps kinds of thing to categories. A profile adds rows of its own and moves a kind to another category by its name, and a name no row has is refused. A thing's kind comes from Wikidata's "instance of", followed up its "subclass of" chain, and the nearest row of the table wins. What a class is itself an instance of does not count, for a claim may name no class at all: a page filed as an instance of one television series is no series. A row can leave out what the chain files under it and the row does not mean: to Wikidata a philanthropist is an activist, and a teacher a scientist. A row can also say how many steps up the chain it reaches, down to none: some classes are right only for what names them. What a thing is a season of can make its kind finer and never another: to Wikidata a season of the Premier League is a sports season and nothing of football, so the league says which sport, and MotoGP is a sports discipline too, so its season stays a competition. Creative works also use genre.
- A page of Wikimedia's own, a list or a disambiguation page, is no thing. It is known by its class or a class above that, in the same way: to Wikidata "future event" is an instance of a reason to deprecate a claim, an internal entity, and the 2030 World Cup is no internal page.
- **People** are all one kind, so they are mapped by occupation, and most have several. Each occupation counts for the row nearest to it. Which of those rows the person is known for is read from the item's description, in the profile's languages: the row it names first wins. A row is named by its own occupations, and by the person's occupations and positions under it: "American rapper and actor" is a musician, "president of the United States" a politician. Counting cannot tell. On the 2,000 most-read pages of each wiki in December 2026, where the description named an occupation the item held, the row covering most occupations agreed with it for 91% of 1,015 English people and 86% of 721 Arabic ones, and of the disagreements read, the description was right in about four of five in English and three of four in Arabic. No way of counting that was tried closed more than a point of the gap.
- Two things hold the description back. A footballer, football coach, cleric or politician by more of the person's occupations than any other row stays one, whatever is named first. A description that names none of the rows leaves the count to decide: the first of those four rows, or else the row covering most. A name is matched as whole words, and Arabic writes "and" onto the word after it, so there a name behind one is not read. Positions held lend their names, and by themselves sort only a person no occupation does: a general who governed a province is no politician. A group the item says a person is part of sorts only one whom neither does, and only a group a row names: of many companions of the Prophet Wikidata says that they were one, and little else.
- **Region** is a separate label from the thing's country links. A question about a Saudi football club is both sport and Saudi.
- Prose facts and ready-made questions get categories from their source (Wikipedia categories, or a column in the file).
- The table stays coarse. Every row is read against real data, and a row beside a near one takes things from it. What is finer than a kind is a thing's types (below), not more rows. A row could not reach most of it anyway: Wikidata keeps a model's fine type on the item's own "subclass of", so the AK-47 is an instance of "firearm model" and a subclass of "assault rifle", and no page on the English list is an instance of "assault rifle" or "sports car".

**What the layer holds.** Per thing: its ID, its name and accepted spellings (from Wikidata's aliases) in each language of the profile, its kind, category and regions, its fame with the parts that made it up, and later a picture (step 8). A guessing game can use this file and nothing else.

**Types.** From step 1b a thing also carries its types: the classes its item names under "instance of" and "subclass of", and its occupations. The kind is the engine's word, and the types are Wikidata's: they pass the stability gate (§10) and no other check, a wrong one is passed on, and a missing one does not mean no. A terms file gives each type its name, the classes above it and how many things carry it, so an app can ask for every sports car and know how many it will get. Measured on the English list on 2027-01-01: 6,018 types, three to a thing at the median, 340 of them on 20 things or more and 3,387 on one alone.

## 7. Facts and sources

**Fact.** One statement about a thing, kept language-neutral: the thing, the property, and the value. The value is another thing, a number with its unit, or a date with its precision. Each fact also carries:
- an "as of" date, where the source gives one;
- its source, a link, and a licence label (§12);
- when the engine first saw this value and when it last saw it (§10).

A statement with an end date is history. Only patterns about the past use it.

A fact's ID comes from the thing, the property and the context, not from the value. The context is whatever narrows the statement, such as a season or a role. When the value is updated, the fact keeps its ID and its history: "population of Riyadh" is one fact however often the number changes.

**Which facts are kept.** Of a kept thing: its dates, its numbers, and its ties to other kept things, for the properties on a list.
- The list is data, starts short and grows by the rule below. It leaves out what is personal about a living person: religion, ethnicity, health, partners, convictions. Measured on 2027-01-01: religion alone is 4,579 of the 142,280 ties within the Arabic list.
- Both ends of a tie are kept things, so both have a name and passed screening, and nothing a profile excluded comes back as a value. A value that is no kept thing is fetched and screened only when a pattern needs it. Measured the same day, across every property: the 20,000 things of the English list point at 296,341 items, 14,529 of them on the list, and 190,209 ties join one of its things to another.
- A kept fact is published with the stability gate behind it and nothing more (§10). It is Wikidata's word until a statement stands on it.

Things and ties make a graph, and it is published as the same tables (§11): no graph store, and no copy of Wikidata. A graph database is a program an app runs for itself, and the engine publishes files: an app that wants one loads the two tables into its own. At this size none is needed. Measured on 2027-01-01: the whole English graph, every thing with its name and every tie across all properties, is 1.3 MB as one compressed file, and fits in a browser's memory.

**Prose facts** ("hooks") are sentences in their own language, with links to the things they mention.

**Ready-made questions** have a question, an answer, and optionally choices, a category, a picture and their own ID. They come from table files and from open question sets. Their source vouches for the answer, so the fact-level gates in §10 don't apply to them. They get the automatic checks and the same scoring as everything else. A ready-made question that matches a generated one, by answer and near-identical wording, joins its fact group.

**Sources.** Each source is a plug-in with one job: fetch what changed since the last run and reshape it into facts.

| Source | Step (§14) | Notes |
|---|---|---|
| Wikidata | 1 | The backbone. Read by item ID, 50 per request, for the candidate things and the things their values point to. The IDs come from each wiki's own API, by page ID (§6). An item is fetched again only when its revision number has changed. The query service is used only for small "list the IDs" lookups. |
| Page-view dumps, QRank | 1 | Fame (§6). Refreshed monthly. |
| Table file: CSV, JSON or YAML from a path or a link | 1 | The generic "bring your own things, facts or questions" source. A developer drops in a file. A non-technical person publishes a Google Sheet as a CSV link, which needs no Google login or API. An app's existing hand-written questions come in this way, so they get scored by answers like everything else. |
| World Bank indicators, Our World in Data | 2 | Clean, dated, comparable numbers per country, for closest number and which is more. |
| Topic and regional lists | 4 | Things a profile asks for by rule, such as Saudi TV series, Gulf football clubs or every assault rifle, from Wikipedia category members and scoped Wikidata lookups. They join the candidates and are screened and ranked like the rest. This is how a regional or topical gap gets filled without anyone typing. Measured on 2027-01-01: Wikidata files 283 items as assault rifles, and 12 of them are among the English list's 20,000. |
| Ready-made question sets | 4 | Mintaka: 20,000 human-written questions with Arabic among its translations and answers linked to Wikidata. Its topics lean American, so the fame filter will keep only part of it. Open Trivia DB: about 4,000 English questions. |
| Wikipedia "Did you know" / «هل تعلم» hooks | 5, needs AI | Surprising by design, but usually about obscure subjects. The English archive is large; the size of the Arabic one is unchecked. |
| National statistics portals | 7 | Local numbers. Messy formats (Excel, PDF), so one plug-in per portal. |
| Wikimedia Commons images | 8 | For picture formats. Credit is kept per image. |

**Rule for adding anything: measure before wiring it in.** A new source, pattern set or AI use starts as a small trial. The trial reports its yield (facts in, statements and questions out, which checks rejected how many) and produces a sample sheet a person can read in ten minutes.

**Being a polite client.** The engine identifies itself with a User-Agent that carries the repo's URL as contact, never a personal email. It throttles itself, keeps what it fetched in its state so nothing is asked for twice, and uses a bulk dump wherever one exists. Wikimedia began enforcing rate limits in 2026. As published on 2026-12-24, and marked there as subject to change: 10 requests a minute for a client with no contact in its User-Agent, 200 with one, and more for a logged-in account. So a full-size run needs a contact in its User-Agent, and an access token can be configured for larger runs.

## 8. Statements and questions

### Patterns and statements

A pattern says: for this kind of thing and this property, here is how to say it, and here is how complete the data is. Patterns are data files, not code, so adding "director of a film" is a few lines.

Each pattern has up to four short phrasings in a language pack:

| Phrasing | Example | Used for |
|---|---|---|
| **Statement,** with the answer marked | «عاصمة أستراليا هي [كانبرا]» | the statements layer; true or false; any format, with the answer blanked |
| **Question** | «وش عاصمة أستراليا؟» | multiple choice, typed answers, closest number |
| **Clue,** a description that stands for the answer | «عاصمة أستراليا» | who am I?, terse typed questions, crossword-style grids |
| **Label** for the property | «عدد السكان» | which is more, put in order |

Only the statement is required. A format whose phrasing is missing falls back to the statement with a blank where it can, and is skipped where it can't.

Every pattern declares how complete the property is for that kind of thing:
- **Single:** exactly one right value, such as a country's capital or the year a club was founded. Any other value is wrong.
- **Complete set:** the recorded set is the whole set, such as the countries bordering a country. Membership questions are allowed.
- **Open:** the recorded values may be incomplete, such as awards, clubs played for, or cast. These are never used to claim that something is *not* the case.

An item that breaks its pattern's declaration is skipped for that pattern: a country with two current capitals gets no capital statement.

Every pattern also declares its shelf life, how long its fact keeps:
- **For good:** a fact about a point in the past, such as a year of birth, a film's director or the winner of the 2010 World Cup. A measurement its source dates, such as a population, keeps for good too once the wording or the note names the date: "in 2022" stays right when the number moves.
- **For a stated time** after its source last confirmed it: a fact that is true now and can change, such as a player's club, the holder of an office or a country's capital. A measurement with no date at its source is one of these.

A pattern is written to keep for good wherever its fact allows: "which club did he join in 2023?" cannot go out of date, and "where does he play?" can. One that keeps for a time names what shows its fact still holds, a start date and no end date for example, and an item without that is skipped. The time starts as a judgement, and is then set from how often that property's values change in the engine's own snapshots. §10 says what the shelf life is used for.

A **statement** is a pattern applied to one fact in one language. Statements are the second layer. An app can show one as a did-you-know line, blank the marked answer for people to fill in or bluff on, or put one on a flashcard.

The catalogue starts small, with a few dozen kind-and-property pairs that are safe, and grows by the measure-first rule (§7).

### Formats

A format is a rule that turns one or more statements into a question. Formats work on statements, so a new pattern feeds every format it suits with no more writing. All of these are in scope; the step says when each arrives. The engine tags each question with its format, and each app decides how to present it.

| Format | Built from | Example | Step |
|---|---|---|---|
| Which is more / which came first | two statements of one pattern | «مين أقدم: الهلال ولا النصر؟» | 1 |
| Typed answer | one statement with one short answer, plus accepted spellings | a question with no options | 1 |
| Multiple choice | one statement and its wrong options | one of four, with smart wrong answers | 2 |
| Closest number | one statement whose answer is a number | «كم يتسع ملعب الجوهرة؟», closest guess wins | 2 |
| True or false | one statement as it is, or with a provably wrong value swapped in | from facts; from hooks once AI is on | 4 |
| Who am I? | several clues about one thing, from hard to easy; quizbowl's "pyramid" rules apply | clues that narrow down to one club | 6 |
| Put in order | several statements of one pattern, sorted by value | four things by year or size | 6 |
| Odd one out | three statements that share a value and one that doesn't | three share something and one doesn't | 6 |
| Pick all that apply | one complete set | «وش الدول اللي تحد السعودية؟» | 6 |
| Pictures | a thing's image | logo, landmark, slow zoom reveal | 8 |
| What connects these? | needs AI | four things with one hidden link | 9 |

A pattern can switch a format off, or give one format its own wording where the shared phrasing reads badly.

A **recipe** is one pattern in one format. Recipes are the unit the engine learns about (§9): "capital, as multiple choice" can turn out dull while "capital, as a who-am-I clue" works.

### Wrong answers

The best wrong answer is what people wrongly believe. Sydney is a better wrong answer than Tokyo for "capital of Australia". Before there are answers to learn from, the best guess at what people wrongly believe is the most famous thing in the same context: Australia's most famous city is Sydney.

| Answer type | Where wrong options come from |
|---|---|
| Things | Candidate things of the same kind and context (same country or league) and similar fame |
| Numbers | The same figure for neighbouring things (the capacity of other Saudi stadiums), not arithmetic on the right answer |
| Years | Dates of related events in the same era and topic |
| Prose | AI proposes; a different model checks each one against the source |

Rules:
1. **Provably wrong.** An option is used only where the pattern's completeness class makes it wrong. "Not recorded" is never enough.
2. **Not secretly the same thing.** No option may be part of the right answer, contain it, replace it, be replaced by it, or share a name with it.
3. **Fair gaps.** Numbers must differ from the right answer by a clear margin, come from the same source, and refer to comparable years. Dates are compared at their coarser precision. The same margins decide which pairs are allowed in "which is more" and "which came first".
4. **Same shape.** All options are names, or all are numbers, of similar length. No "all of the above".
5. **Similar fame** to the right answer.
6. **Store about six, in order of preference.** An app shows the first three. The engine reorders them between releases to try the others, and answers later settle which ones catch people (§9).

A statement carries the same wrong options as its plain question, so a bluffing game can use them as ready-made lies.

### Wording and language packs

Wording lives in message files, one set per language and tone, in Project Fluent's file format. A message has placeholders and written variants. The engine picks a variant by a thing's grammatical gender and by a number's plural category, taken from Unicode's language data (CLDR). Arabic has six such categories, which matches how Arabic counts nouns. Each phrasing of a pattern has several versions so questions don't all sound alike; the choice is fixed per question, not random per run.

A language pack is a plug-in containing:
- the message files, in one or more tones;
- a small table of kinds of thing with their noun and gender in that language ("club" is masculine in Arabic, "city" feminine);
- number and date formatting, including which digits to use;
- how typed answers are normalised (Arabic treats أ/إ/ا alike; English ignores case and "the");
- the Wikipedia that stands for that language's readers, unless the profile names others;
- the AI prompts for that language.

A pack can start with statements alone and add the other phrasings later. If a pack has no wording for a pattern, the engine skips that pattern for that language.

Names of things come from the page's title on that language's wiki first, with any bracketed note at the end removed, and from Wikidata's label when there is no such page. The label becomes an accepted spelling. This order was measured, not assumed: the Arabic label of the Saudi singer محمد عبده is his full legal name, محمد عبده عثمان العسيري, while his page is titled محمد عبده (مغني). How good the names are across a whole list is still a risk, and step 1a will show how big. A profile can add its own wording files on top of a pack, so an app's house voice never has to live in the public repo. Words from another language inside a question (brand names, mostly) are fine; a profile can switch on a check against them.

CAMeL Tools, an Arabic language toolkit, is an optional extra, used for guessing the gender of nouns the table doesn't cover.

### AI (optional, off by default)

AI is used in four ways, in rising order of risk:

1. **Answering** (step 3). A panel of models answers each question without seeing the key. Nothing is written or changed. When most of the panel agrees on an option the key calls wrong, the question is set aside and must pass the stricter source guards in §10 before it returns. The panel's answers are kept as their own answer feed (§11). They never count toward human difficulty unless they are shown to predict it.
2. **Polish** (step 3). A model rewrites only the wording of a question that a template made, in the profile's voice. The answer and options are never touched. A rewrite is accepted only if:
   - every name and number from the original is still there;
   - a *different* model, given the facts and the new wording, still picks the same answer. This catches a rewrite that quietly turned "older" into "newer".

   If either check fails, the template's wording is kept.
3. **Hooks into questions** (step 5). A model writes a statement and a question from a prose fact. A different model must answer it from the source text alone and quote the sentence that supports the answer. The quote must appear in the source word for word.
4. **Proposing wrong options for prose questions, and "what connects these"** (steps 5 and 9), behind the same checks.

Rules for all four:
- **Any provider.** Models are named in the profile and reached through the OpenAI-compatible chat protocol that most providers offer, behind a small interface so another client can be swapped in.
- **Entrance test.** Before a model answers, writes or checks for real, it does the job on a few hundred test items built automatically from facts with known answers. A checker is also given planted mistakes (a flipped comparison, a swapped name) that it must catch. A model below the bar is not used.
- **Spending cap** per month, counted from tokens and the prices in the profile.
- **Nothing is paid for twice.** Results are stored by a hash of the model and its input.

### IDs that don't move

- A statement's ID comes from its fact, pattern and language.
- A question's ID comes from its fact group, recipe and language. Rewording a question does not change its ID, so its answer history survives.
- A ready-made question keeps the ID its file gives it, or gets one from its text.
- Each wrong option has its own ID, so answers can be counted per option.
- Building is deterministic: any choice that looks random (which phrasing, which candidates) is derived from the item's ID. A run makes new items only for new or changed facts, so one week's release differs from the last only where something really changed.
- When a fact's value changes, its statements and questions keep their IDs and get the new answer. Answers from before the change stop counting toward their difficulty.

## 9. Scores, pools, and learning from answers

A thing carries fame. A statement carries fame, surprise, and the predicted share of people who know its answer. A question carries four scores and a confidence. Every item also has a weight in each pool it belongs to.

**Fame** comes from the things in the item (§6).

**Surprise** has four sources:
- **The obvious guess is wrong.** A naive person picks the most famous option, or assumes the more famous of two things is the bigger or older. When that guess fails, the question is a good trap. This needs no answer data.
- **One of the few.** A value that is rare among things of a kind. It is counted only for properties recorded for nearly all things of that kind; otherwise "rare" just means "nobody entered it".
- **Superlatives.** The biggest, first or oldest within a clear, complete group, where first place beats second by a fair gap.
- **Real answers,** once there are some: the share of people who pick the most popular wrong option, and how far and in which direction closest-number guesses miss.

**Difficulty** is the share of an average group that gets the question right.
- Before any answers, it is predicted from what is known about the question: how famous its things are, its format, recipe and category, and whether it is about the audience's home region.
- With answers, one small statistical model is refitted on every run from all the records. It does three things at once:
  - it allows for strong and weak groups, so a question only quiz fans have seen doesn't look easy;
  - it allows for lucky guesses (one in four on a four-way choice);
  - it shares what it learns: what is learned about one question also updates its recipe, category and fame band, so questions nobody has answered yet get better predictions too.
- A question's own record counts for more as its answers add up.

In technical terms this is a Rasch model with a guessing floor. Each session gets one ability value, estimated from how it did across its questions. A question's difficulty is predicted from its features plus its own adjustment, and that adjustment is shrunk toward zero while data is thin. It needs only numpy and scipy, and it refits from scratch in seconds, so the order of records doesn't matter and a run can be repeated exactly. For closest number there is no right or wrong, so difficulty is the typical size of the miss.

**Why sharing matters.** A small app produces a few hundred answers a week at best, and a new one far fewer, against thousands of questions. Most questions will have a handful of answers for months. Learning about *kinds* of question pays off first; learning about single questions takes much longer. Even the shared model needs a few thousand answers before it says anything reliable. So the starting scores have to be good enough to ship on, and the parts of this section that need answers are built when the data exists (§14).

**Checking the starting scores without answers.**
- The review sheet (§12) is read at the end of every build step. It catches recipes that read dry. It is a judgement by whoever reads it, not a measurement.
- Public answer data can test whether fame predicts what people know. Two candidates were found. One is a geography practice data set from slepemapy.cz, whose audience is Czech, so Czech Wikipedia's views are the matching signal. Its terms allow academic research only, and no analysis of it may go into a commercial product. An engine that any app can build on cannot promise that, so the set is not used without its authors' leave. The other is quizbowl questions from Protobowl: 782 questions with the Wikipedia page of each answer, under MIT, and beside them what 35 groups of players answered, with no licence stated. A [first look](reviews/2026-12-fame-vs-answers.md) on it: views and right answers rise together, weakly over all pages and clearly for people, and views from ten years back, nearer the years the questions were written, do better than today's. The record fits the question poorly, so an app's own answers remain the real test.
- The difficulty model can be tested on simulated people before real ones exist.

**Fun** combines:
- people's vote, where an app collects one (fun or boring);
- answer patterns that need no tap: whether the question sits in the sweet spot (neither everyone right nor everyone guessing), whether one wrong option catches many people, and how long people take;
- other signals an app sends, such as emoji reactions. These are recorded, and they are used only once they are shown to predict the vote.

Votes will be scarce, so fun is shared the same way as difficulty: by recipe, category and source first, and per question as votes add up. Before any votes exist, fun is an estimate from surprise, fame and format, set by judgement. It stays untuned until votes exist.

**Confidence** says how many answers stand behind a question's numbers: none, some or plenty.

**Pools and purposes.** A profile defines one or more pools. A pool is a named selection from one layer for one purpose. It sets the layer, the formats and categories allowed, the purpose, the size, and a minimum per category and format so no choice in an app's menu runs dry. It can also set the least shelf life an item may have (§8), for an app that loads a release seldom.

A pool can also take a rule, in the language of the exclusion rules (§6), and then holds only what the rule matches: every thing under "sports car", or every film of one country. A quiz on one topic is such a pool and no new kind. It is only as deep as the list is, and a topic list (§7) is what deepens it.

A **purpose** says what "best" means: how the scores are blended into a weight, which difficulty band to aim for, and how strongly to favour untested items. Three are built in:

| Purpose | Favours | Used for |
|---|---|---|
| `play` | famous things, surprising answers, and a difficulty in the middle, so a table can argue | quiz questions |
| `stump` | a famous subject with an answer few people know | statements to bluff on; hard rounds |
| `known` | fame alone | names to guess |

A purpose is a short entry in a data file, so a profile can define its own. Two more are sketched, and not built until someone wants them: `cover` (every item of chosen patterns, for study) and `probe` (obscure, regional or recently changed facts, for testing a language model).

- Within a pool, each item has a weight. An item can sit in several pools with different weights.
- Untested questions get a bonus that shrinks as their answers add up. This is how new questions get tried, without the app needing any logic for it.
- A pool keeps the best N by weight.
- A smaller pool means each question is asked more, so the engine learns faster. A bigger pool means fewer repeats across an app's whole user base.

An app draws items at random in proportion to weight. Two rules are the app's job: no two questions about the same thing in one session (each question lists its things), and no fact group its people have already seen.

**What answers change.** Nobody acts by hand; each run applies these. The reports row works from the first report and is built in step 1. The other rows wait for data.

| What comes back | What it updates | What the next run does |
|---|---|---|
| Right and wrong counts | Difficulty | Re-predicts it and moves questions between easy, medium and hard |
| Which wrong options were picked | The options | Swaps out options nobody picks; keeps the ones that catch people |
| Fun and boring votes | Fun | Weights the question up or down; retires it once enough different sessions agree it is boring |
| Reports, or most people choosing the same "wrong" option | "The answer key may be wrong" | Sets the question aside and re-checks it against its sources. Then it is put back (it was a good trap), fixed from the source, or dropped |
| Guesses in closest number | Surprise and typical miss | A bigger shared miss means a more surprising question |
| How often a name is guessed or passed | Fame | Moves things up or down the audience's list |
| All of it, grouped by recipe, category and source | Which kinds of question work | Makes more of what works; switches off recipes that keep scoring low |

**Answers from models.** The panel in §8 produces a full set of answers on the day of a release, long before a new app has many from people. They are used for one thing, flagging answer keys to re-check. The run report also publishes how each model did by fame band, region and category. They stay out of difficulty and fun.

**Tampering.**
- Only an app's server writes answers, so a phone can't fake a right answer.
- For votes and reports, a session counts once per question however many people tapped, so one table can't vote a question out.
- Nothing is deleted. A retired question stays in the state and can come back.
- Answers never change a question's text or answer key. Only a source can.
- Each feed is kept apart, has its own key, says who answers in it (people or a named model), and can be dropped whole.
- Finer defences, such as spotting sessions that disagree with everyone else, wait until there is enough data to tell signal from noise.

## 10. Quality gates

In order. An item must pass all that apply to it.

1. **Screening** of things (§6).
2. **Stability.** A value is used only after the engine's own snapshots have seen it unchanged for N days (default 14, which with weekly runs means three sightings). Most vandalism is undone within days, so this keeps a run from catching a value mid-vandalism. A fresh install therefore releases nothing from Wikidata's facts until its third run, unless the window is set to zero for a trial. Deprecated statements are ignored, and preferred ones win.

   Stability does not catch a value that has always been wrong. Two more guards help there, switched on per pattern, and always applied to a question the model panel or a report has flagged: require a reference other than "imported from Wikipedia", or require a second source to agree (gate 4).
3. **Provably wrong options and fair gaps** (§8).
4. **Agreement.** When two sources give the same fact and differ by more than the fair gap, the fact is dropped.
5. **Automatic checks,** written as SQL queries that must return no rows, plus tests: the answer is among the options, no two options are right, every option has a name in the language, length is sensible, required fields are present.
6. **AI checks,** if AI is on (§8): the checks on polish and hooks, and the answering panel.
7. **The release gate.** A run publishes only if every check passed and the release looks sane next to the previous one. For example: no pool shrank by more than a fifth, no source's count swung by more than half, no category went empty, and no kind lost most of its things. Otherwise nothing is published and the run fails loudly.
8. **People answering** (§9).

Gates 2 to 4 act on facts, so statements and questions inherit them. The things layer passes gate 1 and its own automatic checks.

Wikimedia runs a model that scores how likely a Wikidata edit is to be reverted. It appeared to be live in 2026, but we did not confirm its status. It could be added to gate 2.

**Duplicates.**
- Structured facts share an ID when they have the same thing, property and context, so the same fact from two sources collapses into one and feeds the agreement check.
- Prose facts get the things they mention linked to Wikidata IDs, plus a near-duplicate text check, so near-copies join one fact group.
- Different wordings, formats and languages of one fact are kept on purpose. They share a fact group.

**Going out of date.** A release is right on the day it is built. These keep the next one right, and tell an app how long to trust the one it holds:

- **Nothing is repaired in place.** Every run asks the sources again and derives every item again from what they say that day. The things layer does this now: an item is read again when its revision moved, a claim that left it stops counting, and every page is sorted from nothing. With weekly runs a change at the source is in the next release within a week for an item, and within a month for a page's title, the item a page belongs to, and what is read of the items a claim points at.
- **In doubt, out.** A value that changed waits out the stability window like any new one, and until then its fact is left out: the old value is gone at the source, and the new one is not trusted yet. A fact whose claim left the source, or gained an end date, is retired with everything built on it. What comes back does so under its old ID (§8).
- **Out with any of its parts.** A comparison, a ranking, a superlative or a set lists every fact it rests on. It is left out while one of them is, and keeps only as long as the one that keeps least. A superlative over a group that can still grow never keeps for good.
- **Wording that does not age.** No template says "now", "latest" or "last year", or gives an age. Tense is a written variant picked from the fact's dates: "is" turns to "was" when a person dies or a club folds.
- **An item says how long it keeps.** The shelf life of its pattern (§8) gives a statement or a question the day it expires, or none. An app drops what is past that day, and a pool can ask for a least shelf life (§9).
- **A removal says why.** `changes.json` gives each removed ID its reason: no longer true, under check, or out of the pool. An app that keeps copies drops the first two at once.
- **Rules age as data does.** The kinds table and the exclusion rules name Wikidata's IDs, and Wikidata merges and deletes items. A run asks about the IDs its rules name and takes a merged one under both. A thing whose own item was merged stays under the new ID, and `changes.json` says which became which. What a deletion moves is for the release gate to stop.

Only the first is built. And none of them sees a source that is itself behind the world: a transfer nobody entered is not in the data. Against that stand dated wording, a second source where a pattern asks for one (gate 4), and reports from people (§9).

## 11. The contract: how any app plugs in

The engine and an app meet only through **files in documented formats**. Neither imports the other's code. Every app gets exactly this.

### Release (engine to app)

```
release-0012/
  manifest.json              release number, format version, engine version, profile name, build time, counts, pools
  things.parquet             layer 1: the things, with their names in each language
  statements.<lang>.parquet  layer 2: one file per language
  questions.<lang>.parquet   layer 3: one file per language
  pools/<name>.parquet       one file per pool: item IDs and weights
  facts.parquet              the facts kept about the things: ties, dates and numbers (§7)
  terms.parquet              the types, properties and units the other files name, with their names
  credits.json               sources and licences, ready to show
  changes.json               IDs added, changed and removed since the previous release, and why each was removed
  report.html                the run report (§12)
```

Every Parquet file also comes as `.jsonl.gz`. An app reads only the layers it uses.

A **thing** carries:
- `id`, `kind`, `category`, `regions`, `fame`;
- `names`: per language, its name and accepted spellings;
- `types` (from step 1b): the IDs of its types, which are Wikidata's word (§6);
- `image` (optional, from step 8).

A **fact** carries its `id`, its thing, its property and its value: another thing's ID, a number with its unit, or a date with its precision. It also carries the day the engine first saw the value and the day it last did.

A **statement** carries:
- `id`, `fact`, `pattern`, `fact_group`, `things`, `lang`, `category`, `regions`;
- `text`, with the position of the answer marked so an app can blank it; `answer` and `accept`;
- `options`: the wrong candidates, as for a question;
- `fame`, `surprise`, `p_known` (the predicted share of people who know the answer);
- `sources`, `licence`, `updated`, and `expires` where its pattern keeps for a time: the day to stop showing it (§10).

A **question** carries:
- `id`, `fact_group`, `statements` (the IDs it was built from), `things` (the IDs of what it is about, its answer included), `format`, `lang`, `category`, `regions`;
- `text`; `clue` (the short description, where the pattern has one); `answer` (its text, plus the thing's ID, or the number and unit, or the date); `accept` (other accepted spellings); `image` (optional);
- `options`: the wrong candidates, each with an `id` and `text`, in the order to prefer them;
- `note`: an optional line to show with the answer, such as the year and source of a figure;
- `fame`, `surprise`, `p_correct` (the predicted share who get it right), `level` (easy, medium or hard, cut from `p_correct`), `fun`, `answers` (how many stand behind the numbers), `confidence`;
- `sources`, `licence`, `updated`, and `expires` where its pattern keeps for a time: the day to stop showing it (§10).

A **pool file** lists item IDs with their `weight` in that pool.

Three details:
- Formats with several answers (put in order, pick all that apply) carry `answer` as a list.
- A numeric answer also carries a plausible low and high, so an app can offer a slider or catch a typo.
- Formats that arrive later may add fields, such as the clues of a "who am I?". The format version covers that.

The manifest's format version lets an app refuse a release it doesn't understand. Releases are never edited after publishing; a fix is a new release.

### Other output forms

The release folder is the built-in output. An output form is a plug-in that writes the same content another way. One more is built in, because the project itself needs it: the **review sheet,** a plain table of random items per category and recipe for a person to skim (§12). A spreadsheet for a quiz host, a flashcard deck or a test set for language models would each be a small plug-in. None is built until someone will use it.

### Answers (app to engine), optional

One record per item shown in one session. Counts only:

```json
{ "v": 1, "item": "q_9f2c", "release": 12, "session": "7f3a41d0", "day": "2026-12-18",
  "asked": 6, "answered": 5, "correct": 3,
  "shown": ["o_a1", "o_c7", "o_e2"], "picks": { "answer": 3, "o_c7": 2 },
  "guesses": null, "ms": 5400,
  "fun": 2, "boring": 0, "reports": 0, "signals": { "laugh": 3 } }
```

- `item` is usually a question. It is a statement's ID when an app asked the statement itself with its answer blanked, and a thing's ID when an app showed only a name to guess; `correct` then counts how often it was got.
- `session` is a random ID for one sitting. It is never a room code or anything that lasts.
- `asked` is how many were asked: people at the table, or 1 for a model.
- `shown` lists the wrong options that were on screen. `picks` counts the picks per option, with the right answer under `answer`.
- There are no person, device or group identifiers, and no free text.
- For closest number, `guesses` is the list of numbers guessed and `correct` is null.
- `ms` is the median time to answer. `signals` is optional and app-specific.
- Records arrive in a **feed:** JSON Lines files at a path or a link, with a key if remote. The profile names each feed and says who answers in it, people or a named model. The engine reads feeds at the start of a run and keeps them apart.
- Raw records stay in the profile's private state. Public releases contain only the scores computed from them.

Without answers the engine uses its starting estimates. With them, scores sharpen run by run.

## 12. Running, publishing and safety

**Commands.** Each stage is a command, and `run` does them in order: read answers (if the profile names a feed), build fame and things, fetch, make facts, make statements, make questions, ask the panel and polish (if AI is on), check, score, fill the pools, release. Two more:
- `sample` writes the review sheet: a readable table of random items per category and recipe, for a person to skim;
- `export` writes a release in the public form.

**State.** Everything the engine knows between runs is a folder of Parquet tables: snapshots, things, facts with their history, statements, questions, options, answers, scores, the AI cache and a run log. The engine reads and writes that folder locally. Getting it to and from wherever it is kept is the workflow's job, not the engine's: download the last kept state before a run, and after a build that passed, keep the new state and then publish. The kept state carries the last release folder and every one not published yet, so when publishing stops halfway the next run finishes it. If the build fails, nothing is kept and nothing is published, so the next run starts from the last good state. A state that an older version wrote is not read by guesswork: a table that lacks a column stops the run with one line that names it and what to delete, and the next run fetches that again. That stop suits a person at a laptop and not a run nobody watches, which then fails every week until someone replaces its state. So a table a run builds from the others (the candidates, the things, the pools) is to be built again with no stop, and a table that was fetched, or that no run can build again (a claim's history, the count of releases), is to be brought to its new shape by a step that ships with the change. Only the stop is built.

**Schedule.** Weekly on GitHub Actions; fame is rebuilt monthly, when a new dump appears. November's and December's files of 2026 each appeared on the first day of the next month, so a new month is in a release within a week of it.
- Each profile is its own job, and each job commits a line to a release log in the repo: the release it made, or that nothing changed. The log is the changelog, and it is also the activity that stops GitHub from switching the schedule off in a public repo.
- A failed build publishes nothing and that profile's previous release stays current, while the other profiles go on. GitHub emails the maintainer about the failure.
- A run with AI off needs no secrets beyond the tokens used to publish.

**Run report.** Every run writes one page: counts by layer, source, recipe and category; what was added, changed and retired; what each check rejected; AI spend; how each model on the panel did, by fame band, region and category; how well difficulty predictions matched real answers, against simple baselines, once there are enough; the most and least fun questions; and a sample sheet. It also lists what the sources lack, for an editor there to work through: the best-known pages whose item names no class, and those with no name in the language, passed through the profile's exclusion rules like any output. This page is the trail from question to source, and it is where the project's quality numbers are published.

**Publishing.**
- **Read-only.** Only the project's own runs build releases. There is no path for submitting questions.
- **Code contributions** (a source, a language pack, patterns, an output form) arrive as pull requests the maintainer reviews. The release gate (§10) catches a contribution that changes the data more than expected.
- **Rollback.** Releases are numbered and never edited, so going back means pointing at the previous one.
- **Forks.** Anyone can fork the engine and build their own dataset. The project's dataset is untouched.

**Two kinds of run:**
- **The reference run** lives in the engine's repo. It uses open profiles (English and plain Arabic), with AI off and no answer feeds. It publishes the reference dataset and its run report to Hugging Face and a GitHub Release. Its job is to prove the pipeline against live sources every week, in public. It also publishes the things layer for a wider list of languages, since that layer needs no language pack. The list starts short and grows by the measure-first rule (§7).
- **An app's run** uses the same package with the app's own profile, wherever its developer likes. Its release and state stay private unless exported. `export` writes the public form: filtered by licence, with scores, without raw answer records.

**Licences.**
- Each fact carries a licence label. Nothing is enforced while collecting or building, and a private profile can ignore licences.
- At public export only, anything that can't be shared is left out, and the credits file is written automatically.
- Wikidata, page views and QRank are public domain. World Bank, Our World in Data and Mintaka ask for credit. Wikipedia text is share-alike, so hook-based statements and questions carry share-alike terms.
- The engine's own code is MIT.

## 13. The stack and the repo

| Job | Choice | Notes |
|---|---|---|
| Language and packaging | Python 3.12 or newer, **uv**, a committed lockfile | pip-installable. `exclude-newer = "7 days"` in uv's settings keeps freshly published packages out. |
| Command line | **Typer** | |
| Data shapes | **Pydantic** | thing, fact, pattern, statement, question, profile, pool, answer record, manifest. The contract's JSON Schema is generated from these. |
| Storage and queries | **DuckDB** over **Parquet** files | |
| Fetching | **httpx** | with throttling and retries |
| Wording | **Fluent** message files, **Babel** for CLDR plural rules and number and date formats | The Fluent runtime for Python is small and has had no release since 2023. If it gets in the way, a minimal reader for the same file format is a few hundred lines. |
| Arabic extras | **CAMeL Tools**, optional extra | |
| AI | optional extra: a small client for OpenAI-compatible endpoints | |
| Statistics | **numpy**, **scipy** | |
| Checks | SQL files that must return no rows; **pytest** | |
| Plug-ins | Python entry points | sources, language packs, pattern sets, output forms |
| Scheduled runs | **GitHub Actions**, with actions pinned to a commit | |
| Public dataset | **Hugging Face** dataset repo, plus a GitHub Release | |
| Possible later | a Dagster example wrapping the same commands; DuckLake if the state outgrows plain files | not needed to start |

**Repo, roughly:**

```
src/trivium/   the pipeline: fame, sources, facts, patterns, formats, wording, scores, checks, pools, release
  data/        what ships as data: kinds and exclusion rules now; language packs, pattern sets and purposes later
profiles/      the open profiles behind the reference dataset
examples/      quiz-cli and the explorer: the example consumers
fixtures/      a tiny frozen sample of every source
tests/
```

**Testing.**
- **A fixture world.** A small frozen sample of every source is checked in, so the whole pipeline runs offline in seconds, in tests and in CI.
- **Golden wording files** per language: the expected text for a fixed set of statements and questions, so a wording change shows up in review.
- **Safety tests** that try to break the wrong-answer rules with generated cases.
- **Determinism.** Two runs on the same input produce identical releases.
- **Layers.** The things layer builds for a language that has no pack. Statements build with no format switched on.
- **Contract.** The example consumer runs a session from the fixture release.

**Keeping "general" honest.** `examples/quiz-cli` reads a release and runs a short session in the terminal in English: a name to describe, a statement with a blank, and a few questions. Then it writes answer records. It uses only §11, so a feature that works for one app only breaks this example.

**The explorer** is the second example, and the one a visitor can click. It is one static page with no server and no build step, it reads the files of a release (§11) and nothing else, and a workflow of its own publishes it with each reference profile's newest release, after the reference run and never as a part of it. It lives in this repo beside the other example, so a change to the contract and the change to its reader are one commit.
- It starts on the things file, ahead of the facts. A visitor finds a thing by a name or an accepted spelling, folded as the engine folds a text, browses by category and kind, opens a thing to see its names, its place and the parts of its score, and sees what the last run added and removed.
- Its first game needs fame alone: which of two things is better known to this audience. It is the comparison of step 1c (§14) tried by hand, on the one number a release holds today.
- Ties come with the facts file (§7). Until a release holds one, the page says so and shows none. From then on a visitor opens a thing's ties.
- A tie is shown when its far end is tied to few things. "English" is at the far end of a tie from 11,723 of the English list's 20,000 things, and tells none of them apart. Measured on 2027-01-01: 14,303 of the English things and 10,067 of the Arabic are tied to three or more things that are each tied to a hundred at most.
- A tie is labelled as Wikidata's word until a statement stands on it.
- It is where a format is tried by hand before the engine builds it. "Who am I?" with a tie per clue, and the path from one thing to another, need the graph alone. These games draw on film, television, music and sport.
- It sends no answers back (§16).

## 14. Build order

Each step ends with something new to use, and with a read of its review sheet (§12): what reads dry is fixed before the next step starts.

1. **The core, end to end, one layer at a time.** Each slice ends in a release that something uses.
   - **1a. Things.** Fame from the dumps, screening, categories and names; the release folder with the things file and a `known` pool; the review sheet; the example consumer's first round; the explorer on the things file alone (§13). Snapshots of facts start being kept here, so the stability window (§10) is already served when statements arrive. If the public answer data in §9 turns out to be usable, fame is tested against it here. First public release: the things layer for Arabic and English, marked as an early version. Owed to this slice now that its run publishes unwatched: the release gate's comparison with the release before (§10), the look at the IDs the rules name (§10), and a state that outlives a change of shape (§12).
   - **1b. Facts, then statements.** First the facts file behind the stability gate, a thing's types and the terms file (§6, §7), with the explorer as their first reader: it gains its ties here (§13). Then the first patterns, the Arabic and English packs, and the table-file source. The release gains facts, then statements.
   - **1c. Questions.** Which came first and which is more, from the dates and numbers of 1b, and typed answers: the formats that need no wrong options. A comparison also needs only one wording per property, keeps for good when it compares dates, and takes its surprise from fame alone, since the better known is not always the older. Then the checks and the release gate; pools with the `play` purpose; the run report; reading answer records, and setting a reported question aside. The reference run publishes its first full release.
2. **Multiple choice with provably wrong options, and closest number,** with World Bank and Our World in Data as sources, which feed the comparisons too. The `stump` purpose arrives here, because numbers and years are the first statements worth bluffing on.
3. **AI:** the model interface, the entrance test, the cap and the cache; then the answering panel and polish.
4. **More sources and true or false:** topic and regional lists and the ready-made sets.
5. **Hooks:** statements and questions from "Did you know" text, with AI.
6. **Who am I?, put in order, odd one out, pick all that apply.**
7. **National statistics portals.**
8. **Pictures.**
9. **What connects these?**

The order after step 2 can be reshuffled as answers show what is most fun.

**Built when the data exists, not in sequence: learning from answers.** This is the difficulty model, swapping wrong options, weighting and retiring by vote, correcting fame from guessed names, and the bonus for untested questions. The trigger is a feed of a few thousand answers from people, enough to fit the model and hold some back to test it. Until then the engine only collects, and the model is developed against simulated people.

**Waiting on something outside the build:**
- An output form or a purpose beyond the built-in ones, until someone asks for one.
- Answer feeds from more than one app, until more than one app sends them.
- A write-up comparing the difficulty model with simpler baselines, until there are enough answers.

## 15. Left to the implementation

- Module names, exact table schemas, and field names within §11, including how the answer is marked in a statement and the ID prefixes.
- The file formats for patterns, purposes and pool definitions.
- The first pattern catalogue and the kind-to-category mapping.
- Template wording for the built-in packs.
- Formulas: the fame blend, the surprise scores, the weight blend of each purpose, the model's features and priors, and how a person who didn't answer is counted.
- Default thresholds: fair-gap margins, level cut-offs, pool minimums, the stability window, release-gate limits, retirement counts, the entrance-test bar, and how much of the panel must agree before a key is flagged.
- The run report's layout.
- Whether to use the Fluent runtime as it is or a minimal reader of the same format.

## 16. Open

- **Cheap to reverse until built:**
  - wording is written once per pattern and shared by every format (§8);
  - several named pools with purposes, not one pool (§9);
  - a shelf life on every pattern and an expiry day on what is built from it, and a fact left out while its value is in doubt (§8, §10);
  - a panel of models answers every question as one more check, when AI is on (§8);
  - the reference run publishes the things layer for more languages than it has packs for (§12);
  - types on a thing as Wikidata's word, and a facts file held to a list of properties and to ties between kept things (§6, §7);
  - the explorer before the first statements, and on the things file before the facts (§13, §14);
  - the comparisons as the first questions, ahead of multiple choice (§14).
- **Not settled:**
  - whether the explorer ever sends answers back. It is the first place people would answer, and a static page has nowhere to keep a feed's key (§9), so it would take a small server;
  - whether a thing's picture comes before step 8, for the explorer. 15,125 of the English list's things name one at Wikidata (measured 2027-01-01), and each needs its credit and licence from Commons.

## 17. Prior work

As of December 2026. The list is not exhaustive; a project that already does all of this may exist.

- **Question banks:** [Open Trivia DB](https://opentdb.com/api_config.php); [Mintaka](https://github.com/amazon-science/mintaka). The Arabic multiple-choice sets found on Hugging Face were exam-style model benchmarks.
- **Games built on Wikidata:** [wikitrivia](https://github.com/tom-james-watson/wikitrivia), a "which came first" card game; [quizgen](https://github.com/emiliocortina/quizgen).
- **What makes a fact interesting:** Prakash et al., ["Did You Know? Mining Interesting Trivia for Entities from Wikipedia"](https://ijcai.org/proceedings/2015/446) (2015); Tsurel et al., ["Fun Facts"](https://arxiv.org/abs/1612.03896) (2016).
- **Wrong answers:** a [2024 survey](https://arxiv.org/abs/2402.01512v1) of distractor generation; [Yu et al.](https://arxiv.org/html/2406.13578v1) (2024) on knowledge-graph approaches.
- **People rating questions:** Trivia Crack's [Question Factory](https://triviacrack.help.etermax.com/hc/en-us/articles/360024628014-Question-Factory), which asks "fun or boring" after each question.
- **Difficulty from answers:** Pelánek's [comparison of Elo-style ratings and item response models](https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf) in a geography practice system.
- **Public answer data:** the [Adaptive Geography Practice Data Set](https://learning-analytics.info/index.php/JLA/article/view/4462) from slepemapy.cz, for academic research only by its [terms of use](https://github.com/adaptive-learning/data-public/tree/public/geography); the quizbowl questions released with the [CAIMIRA paper](https://arxiv.org/abs/2410.06524), and the answers of its player groups in a [second table](https://huggingface.co/datasets/mgor/protobowl-11-13-agent-responses) with no licence stated.
- **Fame data:** Wikimedia's [page-view dumps](https://dumps.wikimedia.org/other/pageview_complete/readme.html) and [per-country page views](https://analytics.wikimedia.org/published/datasets/country_project_page/); [QRank](https://github.com/brawer/wikidata-qrank).
- **Vandalism scoring:** Wikimedia's [revert-risk models](https://meta.wikimedia.org/wiki/Machine_learning_models/Production/Language-agnostic_revert_risk).
- **AI data pipelines:** [distilabel](https://github.com/argilla-io/distilabel).

**Projects that turn facts into questions for other uses.** None found covers more than one use.
- **Tests for language models from Wikidata:** [PopQA](https://arxiv.org/abs/2212.10511), 14,000 questions from Wikidata ranked by Wikipedia page views, which is this engine's fame idea used on models; [DyKnow](https://arxiv.org/abs/2404.08700), [KGQAGen](https://arxiv.org/abs/2505.23495) and [LiveSearchBench](https://arxiv.org/abs/2511.01409), which rebuild their questions as Wikidata changes; [WorldBench](https://facctconference.org/static/papers24/facct24-82.pdf), on World Bank figures per country.
- **The closest framework:** [KNIGHT](https://arxiv.org/abs/2602.20135) (February 2026). An AI model extracts its facts from Wikipedia text and writes its wrong options, and difficulty is set by how many hops a question spans. Its authors write that "there is still no widely adopted open-source framework that is reproducible and easy to implement."
- **Tests for models from documents:** [YourBench](https://arxiv.org/abs/2504.01833). This is the crowded area the engine stays out of.
- **For teachers:** [R/exams](https://cran.r-project.org/web/packages/exams/), which writes one hand-coded exercise out to Moodle, Canvas, Kahoot and more; [PhysWikiQuiz](https://arxiv.org/abs/2211.08361), physics questions from Wikidata.
- **Arabic culture test sets for models:** [ArabCulture](https://arxiv.org/abs/2502.12788) (3,482 questions) and the [Saudi Culture Dataset](https://arxiv.org/abs/2510.13481) (270). Both are fixed lists.
- **For learners:** [anki-wikidata](https://github.com/langston-barrett/anki-wikidata), a small hobby project.
- **Models as stand-ins for people:** studies found by search put the agreement between model answers and human difficulty anywhere from 0.35 to about 0.8, depending on method; see [Do LLMs Give Psychometrically Plausible Responses](https://arxiv.org/abs/2506.09796) and [Synthetic Student Responses](https://arxiv.org/abs/2602.00034). They were not read in full. This is why the panel's answers stay out of human difficulty (§9).
