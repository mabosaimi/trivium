# Things for Arabic: the first real build

Built by hand on 2026-12-24 from `profiles/reference-ar.yaml`, as a trial: 2,000 candidate pages and 800 kept, where the profile asks for 60,000 and 20,000. Every request went through the slow tier, 8 a minute, with no account.

## Twelve months of page views

| month | views | read |
|---|---|---|
| 2025-12 | 117,473,731 | 60.8 MB |
| 2026-01 | 120,999,872 | 68.2 MB |
| 2026-02 | 98,180,409 | 58.7 MB |
| 2026-03 | 107,255,663 | 58.7 MB |
| 2026-04 | 103,668,816 | 68.2 MB |
| 2026-05 | 104,356,451 | 84.9 MB |
| 2026-06 | 101,147,029 | 77.6 MB |
| 2026-07 | 102,447,525 | 46.1 MB |
| 2026-08 | 93,343,341 | 40.9 MB |
| 2026-09 | 95,540,789 | 59.8 MB |
| 2026-10 | 92,070,563 | 53.5 MB |
| 2026-11 | 84,272,217 | 58.7 MB |

All twelve totals equal the ones Wikimedia publishes. 736 MB was read in 39 minutes, of which 3 minutes were computing: the rest was the download.

## The things table

2,000 pages resolved to 1,936 items, and their classes and countries to 6,341 more. That took 26 minutes. A rebuild after a change to the rules fetches nothing and takes seconds.

| | pages before | pages after | share of views after |
|---|---|---|---|
| kept | 800 | 800 | 47.0% |
| below the cut | 608 | 735 | 21.2% |
| kind not mapped | 412 | 276 | 13.1% |
| internal page | 55 | 55 | 9.6% |
| not an article | 63 | 63 | 5.1% |
| excluded: adult | 56 | 56 | 2.9% |
| excluded: search bait | 0 | 7 | 0.6% |
| excluded: adult words | 5 | 6 | 0.4% |
| excluded: adult items | 0 | 1 | 0.0% |
| page gone | 1 | 1 | 0.0% |

"Before" is the first run, "after" the run with the changes below. The kept 800 by category: politics 216, film-tv 213, religion 73, geography 61, history 57, music 54, football 47, tech-business 30, arts 22, sport 14, anime-games 6, science 6, celebrities 1. Cars and food have none this high.

## What the sheet showed, and what changed

**Fame leaned too far to local names.** Of the 1,408 things that passed screening, 943 sat at the affinity clamp of +3. A page read mostly in Arabic is, by that measure, as far from the world's taste as the clamp allows, so affinity came out as two values, local or not, and the home boost then counted the same thing again. With the default weights (0.25 and 0.5) a home name at the clamp outranked a world name with about 18 times its views. The United States ranked 833 of 1,408 and Lionel Messi 940, both under the cut, while home names on 4,400 views a month were kept. The profile now sets `w_affinity: 0.05` and `w_home: 0.15`, which caps the lean at about 2 times. The United States is 53rd, Donald Trump 81st, Messi 91st, and the top ten changes by one name: the Prophet Muhammad moves from 54th to 9th. The defaults in the code are as they were: they have not been tried on a wiki the whole world reads.

**Actors filed as singers.** 71 people are both. Row order sent all of them to music. Kind rows can now share a `group`, and in a group the row that covers more of a person's occupations wins. Ten moved to actor, nine of them rightly. 28 have one occupation on each side and still go by row order: about half of those are actors filed under music.

**Hobbies read as professions.** A bridge player, a polo player and a former rugby player came out as athletes. The athlete row moved below politician and into the group: 13 changed, all for the better. Putting the remaining people rows in the group moved 26 more, among them Einstein, Ibn al-Haytham and al-Khwarizmi from writer to scientist. Four look worse: two men of letters and T. E. Lawrence now read as scientists, and Osama bin Laden as a businessperson.

**New kinds.** Religions, political parties, armed organizations, dynasties, regions, sports, television channels, military leaders and military operations, plus governors, rulers, hadith scholars, companions of the Prophet and biblical figures on existing rows. 136 pages went from unmapped to mapped. What is left unmapped is mostly adult topics, which stay that way, and kinds with no category to go to: tribes (18 pages), ethnic groups, languages and signs of the zodiac.

**Three kinds of thing got past screening.** A book with an obscene word in its title: the word joined the profile's list. An adult television channel whose item says only "specialty channel": a rule can now name items, and names it. And seven harmless pages that are read because an adult search lands on them: an obscure film producer, five little-known films, an amusement park whose name starts with "six". Nothing in their facts gives them away. They are listed by hand in the profile under `search-bait`.

## What still reads wrong

- Search bait is found by reading. More of it will sit lower in a full build.
- 150 of the kept 800 have no region. People from before modern states, and people whose citizenship is a state that no longer exists, get no home boost.
- Affinity is two-valued for a wiki with one audience. It needs a better measure before it earns more weight.
- Wikidata's occupations are thin for early Islamic figures. A daughter of the Prophet is a writer because one poem is credited to her, and merchants of Mecca are businesspeople.
- Some caliphs are religious figures and others politicians, by which occupations happen to be listed.
- Princes with only "businessperson" on their item land in tech-business.
- The region row is broad. It took in the Canaanites as a place.
- An item named for a list ("list of Ottoman sultans") is a dynasty by its facts and keeps the list's title.
- Two Turkish series of this season sit in the top 20. Twelve months of medians do not yet tell a season from a classic.

## What a full build would cost

By proportion, 60,000 candidates are about 13 hours at 8 requests a minute. The faster tier needs a contact address and has not been measured.

## Since

Rebuilt on 2026-12-25 from the same pages, with what the English build changed ([its review](2026-12-things-en.md)). The items were fetched again, for their descriptions. The table is of the day's last rebuild, with every change listed under it.

| | pages then | pages now | share of views now |
|---|---|---|---|
| kept | 800 | 800 | 47.4% |
| below the cut | 735 | 817 | 23.7% |
| kind not mapped | 276 | 193 | 10.0% |
| internal page | 55 | 51 | 9.5% |
| not an article | 63 | 63 | 5.1% |
| excluded: adult | 56 | 51 | 2.7% |
| excluded: search bait | 7 | 10 | 0.8% |
| excluded: adult words | 6 | 8 | 0.5% |
| excluded: erotica | 0 | 5 | 0.2% |
| excluded: adult items | 1 | 1 | 0.0% |
| page gone | 1 | 1 | 0.0% |

The kept 800 by category: film-tv 219, politics 205, history 70, geography 66, religion 58, football 46, music 42, tech-business 35, arts 31, sport 12, science 8, anime-games 5, crime 2, celebrities 1.

- **A person's kind is the one the description names first.** Of the 790 things kept both times, 66 changed kind, all of them people. 15 singers became actors. 14 caliphs and rulers moved from religion to politics, and ten commanders from politics to history. Six writers and poets left politics. Ibn Sina and Ibn Khaldun are scientists, and Osama bin Laden is a criminal. A few read worse: a guitarist is an actor, and a chief of Mecca a businessperson, as his description starts with "merchant".
- **New kinds.** The Kaaba and a mosque are landmarks, three consorts are under politics, two songs and a region came in, and two architects are no longer painters.
- **The sheet lists the kept things read most on phones.** Three films at its top, read through adult searches, joined `search-bait`. Two Arab productions at 97% and 98% stay: their titles catch such searches too, and they are known for themselves.
- **No article fell under the floor.** The lowest share of views from phones among the articles is 56%, where the floor is 5%.
- **A name behind "and" is not read.** Arabic writes "and" onto the next word, so of "مطربة وممثلة" neither name is matched and the count decides. Matching a name behind the "و" was tried on the 2,000 most-read pages and taken back. It moved 18 kinds. 13 footballers became coaches, as "لاعب ومدرب كرة قدم" names only the coach in full: right for Mourinho and Flick, wrong for Maradona and Henry. Four singers became actors: right for a dancer, wrong for Umm Kulthum, Fairuz and Sherine, since "مطربة" is no name Wikidata holds for the singer and the actress named second won alone. A commander who was a poet became a writer.
- **Four real things had been filed as internal pages**: Jeddah Tower, the 2030 World Cup, the flat Earth and the Prophet's lineage. Wikidata calls classes like "future event" and "building under construction" instances of an internal entity, and the rule took that step. It now follows "subclass of" alone, and 51 pages are internal. Jeddah Tower is a landmark since. The other three have no kind: no row covers a superseded theory or a family tree, and for the World Cup Wikidata ranks "future event" first.
- **Rows for what the full build showed missing.** 28 kinds: tribes, peoples, families, languages, flags, currencies, surahs, religious concepts, treaties, revolutions, legislatures, ideologies, broadcasters and more. 55 pages here got a kind, and 16 of them are among the 800: the families of two Saudi kings, the Assads and Saddam Hussein's family, Arabs, Druze, Quraysh and Amazigh, three tribes, Arabic and English, the Ballon d'Or, and Tom and Jerry. One reads oddly as a thing: "إنا لله وإنا إليه راجعون", the verse said at a death. Sahih al-Bukhari is a book, by a row held to the class "written work" itself: a few steps under it Wikidata keeps the QR code. A ruling on masturbation came in as a religious concept, and its word joined `adult-words`.

Still wrong, beside the list above: couscous has no kind, as to Wikidata it is a class of dish and no instance of anything. Of the first four caliphs two are under religion and two under politics.
