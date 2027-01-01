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

By proportion, 60,000 candidates are about 13 hours at 8 requests a minute. Measured since: 7 hours ([the full build](#the-full-build)). With a contact address a build of this size is about an hour and a quarter, measured on the English one ([its review](2026-12-things-en.md#the-full-build)).

## Since

Rebuilt on 2026-12-25 from the same pages, with what the English build changed ([its review](2026-12-things-en.md)). The items were fetched again, for their descriptions. The table is of the day's last rebuild, with every change listed under it.

| | pages then | pages now | share of views now |
|---|---|---|---|
| kept | 800 | 800 | 47.4% |
| below the cut | 735 | 824 | 23.9% |
| kind not mapped | 276 | 183 | 9.7% |
| internal page | 55 | 51 | 9.5% |
| not an article | 63 | 63 | 5.1% |
| excluded: adult | 56 | 51 | 2.7% |
| excluded: search bait | 7 | 13 | 0.9% |
| excluded: adult words | 6 | 8 | 0.5% |
| excluded: erotica | 0 | 5 | 0.2% |
| excluded: adult items | 1 | 1 | 0.0% |
| page gone | 1 | 1 | 0.0% |

The kept 800 by category: film-tv 217, politics 205, history 71, geography 66, religion 60, football 52, music 42, tech-business 35, arts 31, science 8, anime-games 5, sport 5, crime 2, celebrities 1.

- **A person's kind is the one the description names first.** Of the 790 things kept both times, 66 changed kind, all of them people. 15 singers became actors. 14 caliphs and rulers moved from religion to politics, and ten commanders from politics to history. Six writers and poets left politics. Ibn Sina and Ibn Khaldun are scientists, and Osama bin Laden is a criminal. A few read worse: a guitarist is an actor, and a chief of Mecca a businessperson, as his description starts with "merchant".
- **New kinds.** The Kaaba and a mosque are landmarks, three consorts are under politics, two songs and a region came in, and two architects are no longer painters.
- **The sheet lists the kept things read most on phones.** Three films at its top, read through adult searches, joined `search-bait`. Two Arab productions at 97% and 98% stay: their titles catch such searches too, and they are known for themselves.
- **No article fell under the floor.** The lowest share of views from phones among the articles is 56%, where the floor is 5%.
- **A name behind "and" is not read.** Arabic writes "and" onto the next word, so of "مطربة وممثلة" neither name is matched and the count decides. Matching a name behind the "و" was tried on the 2,000 most-read pages and taken back. It moved 18 kinds. 13 footballers became coaches, as "لاعب ومدرب كرة قدم" names only the coach in full: right for Mourinho and Flick, wrong for Maradona and Henry. Four singers became actors: right for a dancer, wrong for Umm Kulthum, Fairuz and Sherine, since "مطربة" is no name Wikidata holds for the singer and the actress named second won alone. A commander who was a poet became a writer.
- **Four real things had been filed as internal pages**: Jeddah Tower, the 2030 World Cup, the flat Earth and the Prophet's lineage. Wikidata calls classes like "future event" and "building under construction" instances of an internal entity, and the rule took that step. It now follows "subclass of" alone, and 51 pages are internal. Jeddah Tower is a landmark since. The other three have no kind: no row covers a superseded theory or a family tree, and for the World Cup Wikidata ranks "future event" first.
- **Rows for what the full build showed missing.** 28 kinds: tribes, peoples, families, languages, flags, currencies, surahs, religious concepts, treaties, revolutions, legislatures, ideologies, broadcasters and more. 55 pages here got a kind, and 16 of them are among the 800: the families of two Saudi kings, the Assads and Saddam Hussein's family, Arabs, Druze, Quraysh and Amazigh, three tribes, Arabic and English, the Ballon d'Or, and Tom and Jerry. One reads oddly as a thing: "إنا لله وإنا إليه راجعون", the verse said at a death. Sahih al-Bukhari is a book, by a row held to the class "written work" itself: a few steps under it Wikidata keeps the QR code. A ruling on masturbation came in as a religious concept, and its word joined `adult-words`.
- **What reading the full build changed** ([below](#the-full-build)). Hamza ibn Abd al-Muttalib was an athlete, as a hunter is one to Wikidata: the athlete row leaves hunters out, and he is a commander. The hajj is a religious concept, through "fard". Three pages that searches land on joined `search-bait`. They had sat below the cut here.
- **What reading the full English build changed** ([its review](2026-12-things-en.md#the-full-build)). The Champions League, the Africa Cup of Nations and the AFC Champions League Elite went from sport to football: each is a "sports league" or a "recurring sporting event" to Wikidata too, and the nearer class had won.
- **A season's league and weapons**, in January 2027 ([below](#the-full-build)). Eleven pages moved here. Six World Cups, the 2027 Asian Cup and two Africa Cups of Nations went from sport to football, the 2030 World Cup got a kind there, and the AK-47 is a weapon.
- **Companions of the Prophet**, in January 2027 ([below](#the-full-build)). Six pages got a kind here, and one is among the 800: Abdullah ibn Masud.

Still wrong, beside the list above: couscous has no kind, as to Wikidata it is a class of dish and no instance of anything. Of the first four caliphs two are under religion and two under politics.

## The full build

Built on 2026-12-25 at the profile's own size, 60,000 candidates and 20,000 kept, on the trial's state. It took 6 hours 59 minutes at 8 requests a minute with the page views already stored: 58,000 pages resolved, and 58,544 items read with the classes above them. The state is 403 MB.

The "now" columns are a rebuild with the rules as they stand. It fetched nothing and took half a minute.

| | pages as built | pages now | share of views now |
|---|---|---|---|
| kept | 20,000 | 20,000 | 60.5% |
| kind not mapped | 16,496 | 12,247 | 15.3% |
| below the cut | 19,647 | 23,870 | 13.8% |
| internal page | 2,019 | 1,887 | 5.0% |
| not an article | 1,371 | 1,371 | 3.0% |
| excluded: adult | 222 | 226 | 1.4% |
| excluded: search bait | 10 | 113 | 0.4% |
| excluded: erotica | 85 | 120 | 0.3% |
| excluded: adult words | 57 | 70 | 0.2% |
| page gone | 80 | 80 | 0.1% |
| no item, read by programs, adult items | 13 | 16 | 0.0% |

The kept 20,000 by category: film-tv 5,820, politics 3,068, geography 2,336, football 1,702, history 1,624, religion 1,353, arts 1,115, science 824, music 766, tech-business 733, sport 259, anime-games 122, vehicles 87, food 62, crime 52, weapons 41, celebrities 36. 10,374 are people. The least read has 404 views a month.

What it showed, and what changed:

- **Kinds were missing.** More than one page in four had none. The 28 kinds named under "Since" came from reading them, and things with a kind went from 68.8% of the views to 73.7%.
- **132 real things had been internal pages**: Hagia Sophia, Topkapi Palace, the Catholic Church, the House of Wisdom. "Museum" and "school" are instances of an internal class to Wikidata. This is the rule change told under "Since", found at this size.
- **A figure of belief was a fictional character.** The Dajjal is a "literary character" to Wikidata, beside "Quranic figure". A row for that class makes religious figures of him and of ten pages that had no kind, Jesus in Islam, al-Khidr, Elijah and Lot among them. It sits after the religious concepts, so the page on God in Islam, which is both, stays a concept.
- **Phones.** Half the kept things get 89% or more of their views from phones, and one in a hundred 96% or more. 45 get 97% or more. Most of those are harmless pages a search lands on, a Ukrainian band and a French film among them, and a few are real stars: Kareena Kapoor is at 98%. No share splits the two, and there was no ceiling until January 2027 (below).
- **A word inside a name draws searches too.** The keyword rule matches whole words. The kings of Wessex ("وسكس"), succinic acid ("السكسينيك"), a nude by Renoir and the Bourne films, whose name is "porn" in Arabic letters, are all read far more than they are known. Matching inside words would take Sussex and Saxony with them. So the three found among the 2,000 best known were listed by hand: the Bourne series, another film series named "X", and a hawk whose Arabic name holds the words "big black". The rest stay, real things ranked too high.
- **What the English build of this size changed** ([its review](2026-12-things-en.md#the-full-build)). 81 pages moved here. 41 went from sport to football, the Champions League and its seasons most of them. 20 air crashes and accidents got a kind, Saudia Flight 163 and the Bhopal disaster among them. Eight unions are no longer international organizations: the unification of Yemen, the union of the Emirates, a United Arab Republic that was only planned. Nissan, Mazda and Jetour are car makers and no brands. Two deaths and a suicide are no disasters. And a companion of the Prophet went from religion to history: he had been a religious figure as a scribe, which is a cleric to Wikidata, and is a commander now.
- **What January 2027 changed** ([the English review](2026-12-things-en.md#the-full-build)). 416 pages got a kind under the new `vehicles` and `weapons`: 179 aircraft, 174 weapons, 32 ships and 31 military vehicles, the F-35, the AK-47 and the M1 Abrams first among them. 102 things of those kinds are among the 20,000. A season goes by its league: 250 pages went from sport to football, World Cups, Asian Cups, Africa Cups of Nations and seasons of the Saudi, Egyptian, Spanish and English leagues, and the 2030 and 2034 World Cups got a kind. The kind `singer` is `musician`.
- **A person goes by what they are part of**, when no occupation and no position sorts them. Of many companions of the Prophet Wikidata says that they were one and names no occupation a row takes. 222 pages got a kind as religious figures, 215 companions and seven of the generation after them, and 118 are among the 20,000: Abdullah ibn Masud, Zaynab bint Ali, Umm Salama and Hafsa bint Umar first. No other page moved.
- **Screening by rule**, in January 2027. `search-bait` was a list of pages found by reading, 18 in the end. It is a bar on the phone share now: a thing is dropped at 97%, or at 98% when it is of home, where well-known Arab actors sit at 96% and 97%. It takes 113 pages here. `erotica` names every erotic genre. A rule reads every claim that is not deprecated, and `adult` a company's industry as well. By these `erotica` takes 120 pages, from 85, and `adult` 226, from 222. `adult-words` ships with the engine, by language, and gained six words: "بورن" is Bourne and Born too, and two Bourne films go with it. Three old books on sex are listed by item. Against the third release of the weekly run, 60 things leave the list of 20,000: 30 by the bar, Kareena Kapoor at place 262 the best known, 18 by `erotica`, six by a word, three by `adult`, and the three books.

Still wrong at this size, beside the lists above:

- 4,358 pages with no kind name no class and no occupation on Wikidata, 5.3% of the views. 1,657 of them are people, 2.1% of the views: relatives of kings mostly, and figures of early Islam whom Wikidata does not file with the companions. Next come letters of the alphabet, signs of the zodiac, anatomy, and people whose occupations have no row: 88 journalists, 78 civil servants, 67 diplomats, 40 judges.
- Two ferries are ships under pages about their sinking: the item is the ship, the page its accident. Dhu al-Fiqar is a weapon.
- Thin occupations sort people oddly. A princess who played field hockey is an athlete, and so is a knight and poet of early Islam, as an equestrian. A cleric and two companions of the Prophet are scientists. Jeffrey Epstein is a businessperson, and so are Khadija and the Prophet's father, under tech-business with about twenty more merchants of early Mecca.
- Five kept names start with "قائمة", list. One is a dynasty by its facts under a page titled as a list: "قائمة السلالة العثمانية", the 123rd best known. The other four are lists that Wikidata files as what they list: a book, a mountain, a region and a planned community.
- English is a home thing. A language takes its countries from Wikidata, which lists several Arab ones for English.
- Apple's Files app is among the 400 best known, by its name, a common word.
