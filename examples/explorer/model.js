// What the page shows of an opened release: each thing with its place, and the ways to find one.
// Nothing here touches the screen, so tests/explorer_probe.mjs runs it under Node.
import { folded } from "./fold.js";

const MISS = 9;
// How many times further down the list the lesser known of a pair sits, at least.
const GAP = 2;

const key = (text) => ` ${folded(text).join(" ")} `;

// 0 is the name as typed, 1 is every typed word at the start or the end of a word, and 2 is inside one.
// The end counts so that a word is found behind an article written onto it, as Arabic writes it. A
// spelling comes half a step behind the name. Among hits as near, the better known comes first.
function nearness(keys, words, typed) {
  let best = MISS;
  keys.forEach((held, at) => {
    if (!words.every((word) => held.includes(word))) return;
    const edged = words.every((word) => held.includes(` ${word}`) || held.includes(`${word} `));
    const step = held === ` ${typed} ` ? 0 : edged ? 1 : 2;
    best = Math.min(best, step + (at ? 0.5 : 0));
  });
  return best;
}

function tally(things, field) {
  const counts = new Map();
  for (const thing of things) counts.set(thing[field], (counts.get(thing[field]) ?? 0) + 1);
  return [...counts].map(([name, count]) => ({ name, count })).sort((a, b) => a.name.localeCompare(b.name));
}

// `wanted` lists languages to show names in, best first. A release that has none of them shows its own first.
export function listOf(release, wanted = []) {
  const spoken = release.about.languages;
  const language = wanted.find((code) => spoken.includes(code)) ?? spoken[0];
  const first = release.changes.previous === 0;
  const fresh = new Set(first ? [] : release.changes.added);
  const things = release.things.map((held, at) => {
    const shown = held.names.find((name) => name.language === language) ?? held.names[0];
    const others = held.names.filter((name) => name !== shown);
    return { ...held, place: at + 1, name: shown.name, names: [shown, ...others], fresh: fresh.has(held.id) };
  });
  const byId = new Map(things.map((thing) => [thing.id, thing]));
  const pooled = release.pools.filter((pool) => pool.layer === "things");
  const inPools = new Set(pooled.flatMap((pool) => pool.rows.map((row) => row.item)));
  const known = pooled.length ? things.filter((thing) => inPools.has(thing.id)) : things;

  // Folding 20,000 things' names is the slow part of opening a list, so it waits until asked for.
  const keysOf = (thing) =>
    (thing.keys ??= thing.names.flatMap((name) => [name.name, ...name.accept]).map(key));

  function find(typed = "", { category = "", kind = "" } = {}) {
    const inScope = (thing) => (!category || thing.category === category) && (!kind || thing.kind === kind);
    const words = folded(typed);
    if (!words.length) return things.filter(inScope);
    const hits = [];
    for (const thing of things) {
      if (!inScope(thing)) continue;
      const near = nearness(keysOf(thing), words, words.join(" "));
      if (near < MISS) hits.push([near, thing]);
    }
    return hits.sort((a, b) => a[0] - b[0] || a[1].place - b[1].place).map(([, thing]) => thing);
  }

  function detail(id) {
    const thing = byId.get(id);
    if (!thing) return null;
    const among = (field) => {
      const same = things.filter((other) => other[field] === thing[field]);
      return { place: same.indexOf(thing) + 1, of: same.length };
    };
    return {
      thing,
      of: things.length,
      inCategory: among("category"),
      inKind: among("kind"),
      above: things[thing.place - 2] ?? null,
      below: things[thing.place] ?? null,
      pools: release.pools.flatMap((pool) =>
        pool.rows
          .filter((row) => row.item === id)
          .map((row) => ({ name: pool.name, purpose: pool.purpose, weight: row.weight })),
      ),
    };
  }

  // Two things for "which is better known": of one category when it has a pair far enough apart.
  function pair(random = Math.random) {
    if (known.length < 2) return null;
    const pick = (from) => from[Math.floor(random() * from.length)];
    const one = pick(known);
    const apart = (other) => Math.max(one.place, other.place) >= GAP * Math.min(one.place, other.place);
    const rest = known.filter((other) => other !== one);
    const far = rest.filter(apart);
    const alike = far.filter((other) => other.category === one.category);
    const other = pick(alike.length ? alike : far.length ? far : rest);
    return random() < 0.5 ? [one, other] : [other, one];
  }

  return {
    about: release.about,
    language,
    things,
    categories: tally(things, "category"),
    kinds: (category = "") =>
      tally(category ? things.filter((thing) => thing.category === category) : things, "kind"),
    find,
    // For a page to call while nothing else is going on, so the first search does not wait.
    prepare: () => things.forEach(keysOf),
    detail,
    pair,
    changes: {
      first,
      previous: release.changes.previous,
      added: things.filter((thing) => thing.fresh),
      removed: release.changes.removed,
      changed: release.changes.changed.length,
    },
    credits: release.credits,
    pools: release.pools.map(({ rows, ...pool }) => pool),
  };
}
