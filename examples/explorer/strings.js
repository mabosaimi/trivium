// The page's own words, in each language it speaks. A list in any other language is shown in English.
// Counts stand after a colon, so no language needs its plural forms.
export const WORDS = {
  en: {
    dir: "ltr",
    title: "trivium explorer",
    skip: "Skip to the content",
    list: "List",
    stamp: (profile, release, day) => `${profile}, release ${release}, built ${day}`,
    things: "Things",
    changes: "Changes",
    play: "Play",
    about: "About",

    find: "Find a thing",
    findHint: "A name, or any spelling of it",
    category: "Category",
    kind: "Kind",
    anyCategory: "All categories",
    anyKind: "All kinds",
    all: "Things",
    found: "Found",
    nothing: "Nothing by that name in this list.",
    more: "Show more",
    fresh: "new",

    pick: "Pick a thing to see its names, its place and what its score is made of.",
    back: "Back to the list",
    unknown: "This list has no thing with that ID.",
    place: "Place",
    of: (place, all) => `${place} of ${all}`,
    inCategory: "In its category",
    inKind: "Of its kind",
    accepted: "Also accepted",
    regions: "Regions",
    rest: "The rest",
    freshHere: "New in this release",
    parts: "What its place is made of",
    views: "Views a month, at the median",
    lean: "This audience's reading of it, against the world's",
    home: "From the audience's home countries",
    yes: "Yes",
    no: "No",
    score: "Score",
    fame: "Fame",
    partsNote:
      "The score adds the three up with weights the list's profile sets. The list is in the order of the score, and fame is the share of the list a thing is ahead of or level with.",
    ahead: "Just ahead",
    behind: "Just behind",
    inPool: (pool, purpose) => `In the pool ${pool} (${purpose}), weight`,
    source: "Its item at Wikidata",
    ties: "Ties",
    tiesNote:
      "What a thing is tied to (a club, a film, a country, a person) comes with the facts file, which no release holds yet. Nothing is shown here until one does.",

    changed: (release) => `What release ${release} changed`,
    since: (release) => `Compared with release ${release}.`,
    first: (release) => `Release ${release} is the first of this list, so there is nothing to compare it with.`,
    added: "Added",
    addedNote: "Best known first.",
    removed: "Removed",
    removedNote: "A release does not name what it drops. An ID opens its item at Wikidata.",
    moved: "Changed",
    movedNote: "A thing counts as changed when any of its fields did, its score included.",

    which: "Which is better known?",
    whichNote: "To the readers this list is built for. Pick one.",
    right: "Right.",
    wrong: "No.",
    monthly: "views a month",
    next: "Next pair",
    tally: "Score",
    keys: "Keys: 1 and 2 pick, Enter brings the next pair.",
    gameNote:
      "A place comes from the engine's fame score: views in a middle month, lifted when this audience reads a thing more than the world does, and when it is from home. More views do not always mean a better place.",
    tooFew: "This list has too few things to play with.",

    aboutList: "About this list",
    profile: "Profile",
    release: "Release",
    stage: "Stage",
    built: "Built",
    engine: "Engine",
    languages: "Languages",
    layers: "Layers",
    months: "Months of views",
    span: (from, to) => `${from} to ${to}`,
    pools: "Pools",
    hash: "Content hash",
    words: "Kinds and categories are shown in the engine's own words.",
    sources: "Sources",
    page: "This page",
    pageNote:
      "A static page. It reads the files of a release in your browser, keeps nothing and sends nothing back: no cookies, no trackers.",
    code: "The code",
    dataset: "The dataset",
    releases: "The releases",

    reading: "Reading the release…",
    missing: "No release was found here.",
    format: (ours, theirs) => `This page reads format ${ours}, and this release is format ${theirs}.`,
    broken: "This release could not be read.",
    oldBrowser: "This browser cannot unpack a release's files. A current Firefox, Chrome or Safari can.",
  },

  ar: {
    dir: "rtl",
    title: "مستكشف trivium",
    skip: "انتقل إلى المحتوى",
    list: "القائمة",
    stamp: (profile, release, day) => `${profile}، الإصدار ${release}، بُني في ${day}`,
    things: "العناصر",
    changes: "التغييرات",
    play: "لعبة",
    about: "حول",

    find: "ابحث عن عنصر",
    findHint: "اسم، أو أي تهجئة له",
    category: "الفئة",
    kind: "النوع",
    anyCategory: "كل الفئات",
    anyKind: "كل الأنواع",
    all: "العناصر",
    found: "النتائج",
    nothing: "لا شيء بهذا الاسم في هذه القائمة.",
    more: "أظهر المزيد",
    fresh: "جديد",

    pick: "اختر عنصرًا لترى أسماءه وترتيبه ومكوّنات درجته.",
    back: "العودة إلى القائمة",
    unknown: "لا يوجد في هذه القائمة عنصر بهذا المعرّف.",
    place: "الترتيب",
    of: (place, all) => `${place} من ${all}`,
    inCategory: "في فئته",
    inKind: "في نوعه",
    accepted: "يُقبل أيضًا",
    regions: "المناطق",
    rest: "البقية",
    freshHere: "جديد في هذا الإصدار",
    parts: "ممّ يتكوّن ترتيبه",
    views: "المشاهدات شهريًا، عند الوسيط",
    lean: "قراءة هذا الجمهور عنه، مقارنة بقراءة العالم",
    home: "من بلدان الجمهور",
    yes: "نعم",
    no: "لا",
    score: "الدرجة",
    fame: "الشهرة",
    partsNote:
      "الدرجة تجمع الثلاثة بأوزان يحددها ملف القائمة. القائمة مرتبة بالدرجة، والشهرة هي حصة القائمة التي يسبقها العنصر أو يساويها.",
    ahead: "قبله مباشرة",
    behind: "بعده مباشرة",
    inPool: (pool, purpose) => `في المجموعة ${pool} (${purpose})، الوزن`,
    source: "صفحته في ويكي بيانات",
    ties: "الروابط",
    tiesNote:
      "ما يرتبط به العنصر (نادٍ، فيلم، بلد، شخص) يأتي مع ملف الحقائق، ولا يحمله أي إصدار بعد. لا يُعرض هنا شيء حتى يحمله إصدار.",

    changed: (release) => `ما غيّره الإصدار ${release}`,
    since: (release) => `مقارنة بالإصدار ${release}.`,
    first: (release) => `الإصدار ${release} هو الأول لهذه القائمة، فلا شيء يُقارن به.`,
    added: "أُضيف",
    addedNote: "الأشهر أولًا.",
    removed: "أُزيل",
    removedNote: "الإصدار لا يذكر أسماء ما يُسقطه. المعرّف يفتح صفحته في ويكي بيانات.",
    moved: "تغيّر",
    movedNote: "يُعدّ العنصر متغيّرًا إذا تغيّر أي حقل فيه، ودرجته منها.",

    which: "أيهما أشهر؟",
    whichNote: "عند القرّاء الذين بُنيت لهم هذه القائمة. اختر واحدًا.",
    right: "صحيح.",
    wrong: "خطأ.",
    monthly: "مشاهدة شهريًا",
    next: "الزوج التالي",
    tally: "النتيجة",
    keys: "المفاتيح: 1 و2 للاختيار، وEnter للزوج التالي.",
    gameNote:
      "الترتيب من درجة الشهرة في المحرّك: مشاهدات شهر وسيط، ترتفع إذا قرأ هذا الجمهور عن العنصر أكثر مما يقرأ العالم، وإذا كان من بلدانه. فكثرة المشاهدات لا تعني دائمًا ترتيبًا أفضل.",
    tooFew: "عناصر هذه القائمة أقل من أن يُلعب بها.",

    aboutList: "عن هذه القائمة",
    profile: "الملف",
    release: "الإصدار",
    stage: "المرحلة",
    built: "تاريخ البناء",
    engine: "المحرّك",
    languages: "اللغات",
    layers: "الطبقات",
    months: "أشهر المشاهدات",
    span: (from, to) => `من ${from} إلى ${to}`,
    pools: "المجموعات",
    hash: "بصمة المحتوى",
    words: "الأنواع والفئات تظهر بكلمات المحرّك نفسها.",
    sources: "المصادر",
    page: "هذه الصفحة",
    pageNote:
      "صفحة ثابتة. تقرأ ملفات الإصدار في متصفحك، ولا تحفظ شيئًا ولا ترسل شيئًا: لا ملفات تعريف ارتباط ولا متتبّعات.",
    code: "الشيفرة",
    dataset: "مجموعة البيانات",
    releases: "الإصدارات",

    reading: "جارٍ قراءة الإصدار…",
    missing: "لم يُعثر على إصدار هنا.",
    format: (ours, theirs) => `هذه الصفحة تقرأ الصيغة ${ours}، وهذا الإصدار بالصيغة ${theirs}.`,
    broken: "تعذّرت قراءة هذا الإصدار.",
    oldBrowser: "هذا المتصفح لا يستطيع فك ملفات الإصدار. نسخة حديثة من Firefox أو Chrome أو Safari تستطيع.",
  },
};

// A code the browser has no name for, or cannot read at all, is shown as it is.
function namer(language, type) {
  try {
    const names = new Intl.DisplayNames([language], { type });
    return (code) => {
      try {
        return names.of(code) ?? code;
      } catch {
        return code;
      }
    };
  } catch {
    return (code) => code;
  }
}

// The words of a language, and its way of writing numbers, days, regions and languages. Digits are
// Western in every language, as they are in the files.
export function speak(language) {
  const code = language in WORDS ? language : "en";
  const plain = { numberingSystem: "latn" };
  const dated = { ...plain, calendar: "gregory", timeZone: "UTC" };
  const days = new Intl.DateTimeFormat(code, { ...dated, dateStyle: "long" });
  const months = new Intl.DateTimeFormat(code, { ...dated, month: "long", year: "numeric" });
  const numbers = new Map();
  return {
    code,
    say: WORDS[code],
    number(value, digits = 0) {
      if (!numbers.has(digits)) {
        numbers.set(digits, new Intl.NumberFormat(code, { ...plain, maximumFractionDigits: digits }));
      }
      return numbers.get(digits).format(value);
    },
    day: (stamp) => days.format(new Date(stamp)),
    month: (stamp) => months.format(new Date(`${stamp}-01T00:00:00Z`)),
    region: namer(code, "region"),
    tongue: namer(code, "language"),
  };
}

// A language in its own words, for the switch between lists.
export function ownName(language) {
  return namer(language, "language")(language);
}
