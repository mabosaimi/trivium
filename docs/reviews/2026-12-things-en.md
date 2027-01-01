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

**The other end of the phone share is not cut.** A page read almost only on phones is often one an adult search lands on: of the 60,000 most-read pages 65 have 95% or more, most of them of that kind. No share splits them from real pages. A film series that such searches land on sits at 95.1%, a broadcaster and a phone above it, Cleopatra at 93% and Indian actors at 92%. The sheet now lists the kept things read most on phones, for a person to read. A bar came in January 2027 ([below](#the-full-build)).

**An adult search lands on harmless pages.** Third, fifth and eighth on the first list were an action film series, a beer and a film, each named with three or four x's. The profile's `adult-words` rule lists the two spellings. A video site and a domain name whose items say nothing adult are named under `adult-items`.

**Fame punished what the world reads.** Affinity measures what an audience reads more than the world does. The world reads English Wikipedia, so there it mostly marks what is American. With the default weight of 0.25 the 2026 FIFA World Cup was 5th by views and 26th by fame, Michael Jackson 18th and 52nd, Cristiano Ronaldo 20th and 57th, Lionel Messi 28th and 172nd. Iran fell under the cut on 352,000 views a month, and so did Kylian Mbappé and Erling Haaland, while names on 125,000 were kept. The profile now sets `w_affinity: 0.05`. The World Cup is 5th, Ronaldo 20th and Messi 35th, and 20 countries came into the 800.

**Wrong kinds at the top.** Jeff Bezos and Elon Musk were politicians, Steven Spielberg a businessperson, Jason Statham a footballer, Ansel Adams an athlete and Jeffrey Dahmer a military leader. A kind went by the row that covered most of a person's occupations, and Wikidata lists everything a person ever did. Now the description decides: among the rows a person's occupations reach, the kind is the one Wikidata's description of them names first. An occupation counts for the row nearest to it in the class tree, a position held counts when no occupation sorts, and a footballer, football coach, cleric or politician still wins outright when that row covers more than any other. Of the 640 things kept in both runs, 64 changed kind, all of them people. About five read worse.

**Stars dropped as adult.** The `adult` rule took nine well-known women, actresses and singers mostly, and a Kubrick film, for an erotic film or a magazine shoot somewhere in their facts. The rule is split in two: `adult` is adult work as such, and `erotica` the wider net. This profile left `erotica` off until January 2027 ([below](#the-full-build)).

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

The page views are 25 GB to download, 91 minutes from a mirror. The reader's 3.5 GB was on a laptop with 16 GB. With DuckDB's memory limit set to 4 GB the largest month, May, still loaded in ten minutes, at 2.9 GB, and matched its total. So a runner with 8 GB has room, though none has run it. By proportion, 60,000 candidates are about 12 hours at 8 requests a minute. Measured since, with a contact address: about an hour and a quarter ([the full build](#the-full-build)).

## Since

**Three real things had been filed as internal pages**: the Catholic Church, the 2030 FIFA World Cup and Eurovision 2027. To Wikidata a class like "future event" is an instance of "reason for deprecated rank", an internal entity, and the rule took that step. It now follows "subclass of" alone, and 65 pages are internal. The Church is under religion. The World Cup has no kind: Wikidata ranks "future event" above "sports season".

**A kind follows "subclass of" alone as well.** Where a claim named no class, the step up from it gave the page that item's kind: in the full Arabic build the Führer was a television series and Halloween an album. Here one page moved, and for the worse: the 2026 NFL draft, filed as an instance of the draft itself, has no kind.

**Rows for what the full Arabic build showed missing.** 28 kinds, from tribes and languages to broadcasters and legislatures. 24 pages here got a kind or a better one: the BBC is a broadcaster and no website, C a programming language, the two houses of Congress are legislatures, Zionism and fascism ideologies, and a Eurovision edition is a television programme. Five are among the 800.

**What the full build changed** ([below](#the-full-build)). Four pages moved here. The Challenger disaster got a kind, and the Champions League and two of its seasons went from sport to football.

**Vehicles, a season's league and an allowance**, in January 2027 ([below](#the-full-build)). Six pages moved here. The 2026 World Cup and two Premier League seasons went from sport to football, the 2030 World Cup got a kind there, the F-35 is an aircraft, and XXXTentacion is back: `adult-words` had taken him for an alias.

Rebuilt with all of the above: 800 kept (34.8% of views), 996 below the cut, 97 with no kind (4.0%), 65 internal.

## The full build

Built on 2026-12-25 at the profile's own size, 60,000 candidates and 20,000 kept, on the trial's state. The first 11,000 pages were resolved at 8 requests a minute, in 28 minutes. The rest ran with a contact address in the User-Agent and took 68 minutes: 47,000 pages, 57,847 items, and 21,635 of the classes, occupations and countries those name. Pages came at about 145 requests a minute. Items came at about 25, as Wikidata takes two to three seconds to answer for 50 of them: the limit of 150 was never near. By proportion a whole build with a contact is about an hour and a quarter. The state is 455 MB.

The "now" columns are a rebuild with the rules as they stand. It fetched nothing and took a minute.

| | pages as built | pages now | share of views now |
|---|---|---|---|
| kept | 20,000 | 20,000 | 53.4% |
| below the cut | 27,026 | 27,838 | 22.2% |
| internal page | 2,212 | 2,212 | 11.2% |
| kind not mapped | 10,352 | 9,352 | 11.0% |
| not an article | 161 | 161 | 0.9% |
| excluded: adult | 194 | 201 | 0.4% |
| excluded: erotica | 0 | 155 | 0.3% |
| excluded: adult words | 18 | 17 | 0.2% |
| read by programs | 28 | 28 | 0.2% |
| excluded: read by programs, named | 2 | 2 | 0.1% |
| excluded: search bait | 0 | 28 | 0.1% |
| page gone, no item, adult items | 7 | 6 | 0.0% |

The kept 20,000 by category: film-tv 8,587, music 1,963, politics 1,477, sport 1,354, geography 1,253, science 905, tech-business 890, arts 819, football 737, history 722, vehicles 295, anime-games 241, crime 226, religion 206, celebrities 200, weapons 77, food 48. 10,327 are people. The least read has 26,372 views a month.

What it showed, and what changed:

- **The phone share is sharper here.** Half the kept things get 74% or more of their views from phones and one in a hundred 89%, against 89% and 96% in the Arabic build. Fourteen had 95% or more, and nine of those were pages an adult search lands on: an extension to the X Window System named "X video", a James Brown single, a Robbie Williams album named for the numeral XXV, a film named "Bokeh". The nine are listed under `search-bait`, a rule this profile did not have. One had been among the 2,000 best known. The other five are real: a Vietnamese and an Indian broadcaster, a Kenyan betting site, an Indian actress and the verse said at a death. So there is still no ceiling.
- **A word takes two more.** `adult-words` gained "porno", for a film and a novel of that name. Below the cut it also takes a band and a Kevin Smith film. "Sex" stays out: it would take Sex and the City, the Sex Pistols and more than a dozen other kept things.
- **Air crashes had no kind.** To Wikidata an aviation accident is a transport collision and no disaster. The `disaster` row now names it, with aircraft crashes and nuclear and chemical accidents. 69 pages got a kind, the Challenger disaster, Bhopal and Three Mile Island among them. The wider class "accident" was tried and taken back: it made a disaster of a halftime show controversy.
- **A suicide was a disaster**, through "tragedy". The row leaves suicides out, and ten pages have no kind now, the deaths of Hitler, Marilyn Monroe and Cleopatra among them.
- **Super Bowls had no kind.** Each is an instance of the Super Bowl, which is no class of competition. Named on the `sports-competition` row, 40 came in. The 41st is Super Bowl XXX, which `adult-words` takes for its three x's.
- **Coaches.** 29 coaches had no kind, of American football and basketball mostly, and 52 more were athletes for having played. A `coach` row under sport takes them, Bill Belichick, Nick Saban and Gregg Popovich among them. Ten more came from other rows, four of them fitness trainers. Association football coaches keep their own row.
- **The Champions League was under sport.** It is a "sports league" to Wikidata beside an "international association football clubs cup", and the nearer class won. The football row now names that class, the one for national teams and the one for the league's editions. 30 pages moved to football.
- **A brand that is something more.** Wikidata calls Indiana Jones, Barbie and Transformers brands beside media franchises, and Nissan and Mazda brands beside car makers. The brand row came first and won. It now comes after them: five franchises and three car makers moved, and a grain spirit is food.
- **A stenographer was a religious figure.** Lina Medina, the youngest mother on record, is a stenographer by her item, and to Wikidata that is a scribe, so an amanuensis, so a cleric. The row leaves the amanuensis out. She has no kind now, and Nicolas Flamel is a writer.
- **The unification of Germany was an international organization**, as a "political union". The row leaves that class out. Four pages lost it: the Italian unification, the two German ones, and French Indochina, which has no kind now.
- **A row for "historical period" was tried and taken back.** It gave 86 pages a kind, the Middle Ages and the Industrial Revolution among them. But the class sits directly on the two world wars and the Cold War, nearer than "war", and it took them, six Chinese dynasties and eight art movements.

Changed in January 2027, on the same state:

- **Aircraft and military hardware had no kind**, and no category to put them in. `cars` is `vehicles` now, with rows for aircraft, ships and military vehicles, and `weapons` is a category beside it. 866 pages got a kind: 350 aircraft, 319 weapons, 138 ships and 59 military vehicles, the F-35, the AK-47 and the USS Gerald R. Ford among them. Thirteen more became ships: HMS Victory and six other museum ships had been landmarks, five cruise ships companies. 269 things of the four kinds are among the 20,000. The class "weapon" holds the Infinity Stones, Excalibur and Mjölnir, so the row leaves out the weapons of fiction, legend and myth.
- **A season goes by its league.** To Wikidata a season of the Premier League is a "sports season" and nothing of football, and the 2026 World Cup was under sport. What a thing is a season of now makes its kind finer: 123 pages went from sport to football, and the 2030 and 2034 World Cups got a kind. Ten more got one as sports competitions, nine NHL entry drafts among them. Taken as it stands the league made a sport of three MotoGP seasons, as MotoGP is a sports discipline too, and a television series of three WrestleManias. So it only refines: its row must be a finer kind of the thing's own.
- **Every musician was a `singer`.** The row takes composers and producers too, and Mozart was one. The kind is `musician` now. A row for singers apart from the other musicians was measured and taken back: 1,351 people moved, Lionel Richie and Phil Collins were no singers by it, and 44 singers became actors or something else, their count split in two.
- **Three x's.** `adult-words` took 23 pages, six of them for a numeral or an alias: XXXTentacion, the 2012 Olympics as the "Games of the XXX Olympiad", Super Bowl XXX, WrestleMania XXX, an army corps and trisomy X. A rule can now name the items it lets through, and the release check lets those hold the word. A thing let through is published with every accepted spelling, so a film whose only match is a stray alias "Xxx" stays out.
- **A person no occupation sorts goes by a group they are part of.** Nothing moved here: the eight companions of the Prophet among these pages each have an occupation a row takes. On Arabic Wikipedia 222 pages got a kind ([its review](2026-12-things-ar.md#the-full-build)).
- **Screening by rule.** `search-bait` listed nine pages. It is a bar on the phone share now: a thing read 95% or more on phones is dropped, 28 pages here, the nine among them. The bar runs through real things: Cleopatra sits at 93%, and Indian actors are read 90% to 92% on phones for themselves. `adult-words` ships with the engine, by language. A word in another accepted spelling takes that spelling and leaves the thing, so no item needs letting through: XXXTentacion and the 2012 Olympics stay, and Super Bowl XXX leaves. A rule reads every claim that is not deprecated, and `adult` a company's industry as well: 201 pages from 193. `erotica` is on as in the Arabic profile, 155 pages. Against the second release of the weekly run, 87 things leave the list of 20,000. 73 go by `erotica`, eleven of them among the 2,000 best known, Madonna and Marilyn Monroe among those. Six go by `adult`, five by the bar, Doordarshan at place 484 the best known, two are pages that programs read, and one is Super Bowl XXX.

Still wrong at this size, beside the lists above:

- 1,972 pages with no kind name no class and no occupation on Wikidata, 2.1% of the views. 188 of them are people, criminals and relatives of the famous mostly. Next come 218 seasons of television series, then academic disciplines, offices, and people whose occupations have no row: 38 journalists, 36 lawyers, 23 socialites. No row was added for these: a season repeats its series, and each of the others is under a tenth of a percent of the views.
- Nine NHL entry drafts are sports competitions, as seasons of the league. The Flying Dutchman is a ship, and the Holy Lance and Aegis are weapons.
- Wikidata's facts sort some people oddly. Seth Rollins, a wrestler, is a chef: it is his only occupation there. A serial killer is a painter, Jack Ruby a businessperson, Prince Harry an athlete for his polo, and Ruth Ellis, the last woman hanged in Britain, a model.
- Bitcoin is a currency, and so under geography. The Titanic is a landmark, as a shipwreck. An apple is a dish.
- Anna's Archive is second on the list, above YouTube, and Z-Library 43rd. Views measure reading, and a page can be read far more than its thing is known.
- Film and television are 44% of the kept things and half of the 2,000 best known.
- The COVID-19 pandemic lists about 130 countries as its regions.
