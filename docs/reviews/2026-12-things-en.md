# Things for English: the first real build

Built by hand on 2026-12-25 from `profiles/reference-en.yaml`, as a trial: 2,000 candidate pages and 800 kept, where the profile asks for 60,000 and 20,000. Every request went through the slow tier, 8 a minute, with no account. The page view files came from a mirror.

## Twelve months of page views

| month | views | read |
|---|---|---|
| 2025-12 | 6,822,630,492 | 1.98 GB |
| 2026-01 | 7,230,285,460 | 2.18 GB |
| 2026-02 | 6,352,436,517 | 2.51 GB |
| 2026-03 | 6,794,115,655 | 2.05 GB |
| 2026-04 | 6,475,256,736 | 2.46 GB |
| 2026-05 | 6,702,741,530 | 2.94 GB |
| 2026-06 | 6,348,604,004 | 2.34 GB |
| 2026-07 | 6,425,342,792 | 1.53 GB |
| 2026-08 | 6,379,131,456 | 1.58 GB |
| 2026-09 | 6,058,815,147 | 1.70 GB |
| 2026-10 | 5,988,536,879 | 1.70 GB |
| 2026-11 | 5,603,132,753 | 1.76 GB |

All twelve totals equal the ones Wikimedia publishes. 24.7 GB was read in 91 minutes, in at most 3.5 GB of memory. A month holds 16 to 41 million English pages, and the 200,000 most read are kept.

## The things table

2,000 pages resolved to 1,987 items, and their classes, occupations and countries to 7,154 more. That took 23 minutes.

| | pages before | pages after | share of views after |
|---|---|---|---|
| kept | 800 | 800 | 34.7% |
| internal page | 69 | 68 | 33.4% |
| below the cut | 914 | 969 | 22.4% |
| kind not mapped | 185 | 120 | 4.7% |
| not an article | 13 | 13 | 2.7% |
| excluded: adult words | 0 | 7 | 0.7% |
| read by programs | 0 | 9 | 0.5% |
| excluded: adult | 19 | 10 | 0.4% |
| excluded: read by programs, named | 0 | 2 | 0.4% |
| excluded: adult items | 0 | 2 | 0.1% |

"Before" is the first run, "after" the run with the changes below. Nine tenths of the internal share is the main page. The kept 800 by category: film-tv 387, politics 91, music 78, geography 55, tech-business 44, sport 39, football 22, history 21, arts 15, crime 13, science 13, celebrities 11, anime-games 5, religion 4, food 2. Cars have none this high.

## What the sheet showed, and what changed

**The first name on the list was a village in Kentucky.** Programs read it: two million views a month, one in ten from a phone, where half of the top articles have three in four. The reader now keeps each page's views from phones, and a page with under 5% of them in its median month is dropped as `automated`. Nine pages went, a chemical compound and a monitoring product among them. The floor is low on purpose. Of the 60,000 most-read English pages 35 fall under it, and most of the 116 between 5% and 15% are pages people read at a desk. The village passes it, and so does a ball of twine at 15%. The profile names both.

**The other end of the phone share is not cut.** A page read almost only on phones is often one an adult search lands on: of the 60,000 most-read pages 65 have 95% or more, most of them of that kind. No share splits them from real pages. A film series that such searches land on sits at 95.1%, a broadcaster and a phone above it, Cleopatra at 93% and Indian actors at 92%. The sheet now lists the kept things read most on phones, for a person to read.

**An adult search lands on harmless pages.** Third, fifth and eighth on the first list were an action film series, a beer and a film, each named with three or four x's. The profile's `adult-words` rule lists the two spellings. A video site and a domain name whose items say nothing adult are named under `adult-items`.

**Fame punished what the world reads.** Affinity measures what an audience reads more than the world does. The world reads English Wikipedia, so there it mostly marks what is American. With the default weight of 0.25 the 2026 FIFA World Cup was 5th by views and 26th by fame, Michael Jackson 18th and 52nd, Cristiano Ronaldo 20th and 57th, Lionel Messi 28th and 172nd. Iran fell under the cut on 352,000 views a month, and so did Kylian Mbappé and Erling Haaland, while names on 125,000 were kept. The profile now sets `w_affinity: 0.05`. The World Cup is 5th, Ronaldo 20th and Messi 35th, and 20 countries came into the 800.

**Wrong kinds at the top.** Jeff Bezos and Elon Musk were politicians, Steven Spielberg a businessperson, Jason Statham a footballer, Ansel Adams an athlete and Jeffrey Dahmer a military leader. A kind went by the row that covered most of a person's occupations, and Wikidata lists everything a person ever did. Now the description decides: among the rows a person's occupations reach, the kind is the one Wikidata's description of them names first. An occupation counts for the row nearest to it in the class tree, a position held counts when no occupation sorts, and a footballer, football coach, cleric or politician still wins outright when that row covers more than any other. Of the 640 things kept in both runs, 64 changed kind, all of them people. About five read worse.

**Stars dropped as adult.** The `adult` rule took nine well-known women, actresses and singers mostly, and a Kubrick film, for an erotic film or a magazine shoot somewhere in their facts. The rule is split in two: `adult` is adult work as such, and `erotica` the wider net. This profile leaves `erotica` off.

**New kinds.** Elections, assassinations, attacks, massacres, genocides, disasters, murders, international organizations, book series, stars and moons, explorers and architects, with a new category, `crime`, for criminals and murders. First-level divisions joined regions, churches, mosques and sacred places joined landmarks, consorts joined politicians, and human traffickers and sex offenders joined criminals. 60 pages went from unmapped to mapped. Every row was judged on both languages' pages, and three were taken back: "written work" made books of treaties, letters of the alphabet and the QR code, "author" made writers of television hosts, and "minister" made a politician of a Baptist minister. What is left unmapped is mostly adult topics, concepts, and kinds no single category holds: awards, media franchises, languages, ethnic groups.

## What still reads wrong

- Ansel Adams is 7th and Cleopatra 12th. Each has about a million views a month, over nine in ten from phones, month after month: something on phones sends readers there. They are real and well known, so they stay, too high.
- Nearly half the list is film and television, and this season's films sit in the top 20. Twelve months of medians do not yet tell a season from a classic.
- The `adult-words` rule takes a famous rapper whose name starts with the three x's, through a spelling Wikidata accepts for him.
- Wikidata's description is sometimes in the wrong order: Nick Jonas is an actor and Brooke Shields a model. Martin Luther King Jr. is a religious figure, as his starts with "Baptist minister".
- A person with no occupation on their item has no kind, whatever the description says. Journalists, lawyers and spokespeople have no row.
- Monarchs, their consorts and first ladies are all `politician`.
- A page that programs read with more than 5% of its views from phones passes. Two were found by reading. More will sit lower in a full build.
- The Nanjing Massacre is dropped as adult: Wikidata classes it as sexual violence.
- Regions are Wikidata's. The First World War belongs to China there, and the Second to Japan.
- Food is two chefs. No dish is among the 2,000 most-read pages.

## What a full build would cost

The page views are 25 GB to download, 91 minutes from a mirror. The reader's 3.5 GB was on a laptop with 16 GB. With DuckDB's memory limit set to 4 GB the largest month, May, still loaded in ten minutes, at 2.9 GB, and matched its total. So a runner with 8 GB has room, though none has run it. By proportion, 60,000 candidates are about 12 hours at 8 requests a minute. The faster tier needs a contact address and has not been measured.

## Since

**Three real things had been filed as internal pages**: the Catholic Church, the 2030 FIFA World Cup and Eurovision 2027. To Wikidata a class like "future event" is an instance of "reason for deprecated rank", an internal entity, and the rule took that step. It now follows "subclass of" alone, and 65 pages are internal. The Church is under religion. The World Cup has no kind: Wikidata ranks "future event" above "sports season".

**A kind follows "subclass of" alone as well.** Where a claim named no class, the step up from it gave the page that item's kind: in the full Arabic build the Führer was a television series and Halloween an album. Here one page moved, and for the worse: the 2026 NFL draft, filed as an instance of the draft itself, has no kind.

**Rows for what the full Arabic build showed missing.** 28 kinds, from tribes and languages to broadcasters and legislatures. 24 pages here got a kind or a better one: the BBC is a broadcaster and no website, C a programming language, the two houses of Congress are legislatures, Zionism and fascism ideologies, and a Eurovision edition is a television programme. Five are among the 800. Rebuilt with all of the above: 800 kept (34.8% of views), 992 below the cut, 100 with no kind (4.1%), 65 internal.
