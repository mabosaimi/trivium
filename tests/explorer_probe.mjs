// Runs the explorer's own modules under Node, for tests/test_explorer.py. JSON in on stdin, JSON out.
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { folded } from "../examples/explorer/fold.js";
import { listOf } from "../examples/explorer/model.js";
import { openRelease } from "../examples/explorer/release.js";
import { WORDS } from "../examples/explorer/strings.js";

const parse = JSON.parse;
const schema = (name) =>
  parse(readFileSync(new URL(`../docs/contract/${name}.schema.json`, import.meta.url), "utf8"));
const SHAPES = { thing: schema("thing"), manifest: schema("manifest"), pool: schema("pool-item") };
const strayed = new Set();

// A value that notes every field read from it that its schema does not name. A shape with no schema
// is held to the fields it came with.
function watched(value, where, shape, root = shape) {
  const named = shape?.$ref ? root.$defs[shape.$ref.split("/").pop()] : shape;
  if (Array.isArray(value)) return value.map((item) => watched(item, where, named?.items, root));
  if (value === null || typeof value !== "object") return value;
  const fields = named ? named.properties : value;
  return new Proxy(value, {
    get(held, field) {
      if (typeof field !== "string" || field === "then") return held[field];
      // Only the writing of the answer below asks for this, of a value the reader passed on whole.
      if (field === "toJSON") strayed.add(`${where} left release.js unread`);
      else if (fields && !(field in fields)) strayed.add(`${where}.${field}`);
      const inner = fields ? fields[field] : named.additionalProperties;
      return watched(held[field], `${where}.${field}`, named ? inner : undefined, root);
    },
  });
}

// The shape of a file's rows, by its path in the folder. One with no schema is held to its own fields.
function watchedParse(text, path) {
  const shapes = { "manifest.json": SHAPES.manifest, "things.jsonl.gz": SHAPES.thing };
  const known = path in shapes || ["changes.json", "credits.json"].includes(path);
  if (!known && !/^pools\/[^/]+\.jsonl\.gz$/.test(path)) throw new Error(`the probe does not know ${path}`);
  return watched(parse(text), path, path.startsWith("pools/") ? SHAPES.pool : shapes[path]);
}

// A fixed run of numbers, so a test sees the same pairs every time.
function steady(seed = 1) {
  return () => (seed = (seed * 16807) % 2147483647) / 2147483647;
}

const brief = (thing) => [thing.id, thing.name, thing.place];

const ops = {
  fold: (texts) => texts.map(folded),

  // Each language's words by name, and whether one is a text or takes something to make one.
  words: () =>
    Object.fromEntries(
      Object.entries(WORDS).map(([language, held]) => [
        language,
        Object.entries(held)
          .map(([word, said]) => `${word}: ${typeof said}`)
          .sort(),
      ]),
    ),

  // Opens a release folder as the page does and walks everything the page can show of it.
  async open({ folder, find = [] }) {
    const asked = [];
    const read = async (path) => {
      asked.push(path);
      return new Uint8Array(readFileSync(join(folder, path)));
    };
    const list = listOf(await openRelease(read, watchedParse));
    const random = steady();
    return {
      asked,
      language: list.language,
      things: list.things.map(brief),
      found: Object.fromEntries(find.map((typed) => [typed, list.find(typed).map((thing) => thing.id)])),
      changes: { ...list.changes, added: list.changes.added.map(brief) },
      pairs: Array.from({ length: 20 }, () => list.pair(random).map((thing) => thing.id)),
      rest: [
        list.about,
        list.credits,
        list.pools,
        list.categories,
        list.kinds(),
        list.things.map((thing) => list.detail(thing.id)),
      ],
    };
  },
};

const [op] = process.argv.slice(2);
const out = JSON.stringify(await ops[op](parse(readFileSync(0, "utf8"))));
process.stdout.write(`{"out":${out},"strayed":${JSON.stringify([...strayed])}}`);
