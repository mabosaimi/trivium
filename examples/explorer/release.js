// Reads a release folder. Every file asked for and every field read is named here and nowhere else,
// so a change to the contract (docs/contract/) has one place to land.

export const FORMAT = 1;

export class Unreadable extends Error {
  constructor(why, detail) {
    super(`${why}: ${detail}`);
    this.why = why;
    this.detail = detail;
  }
}

async function unpacked(bytes) {
  // A host may unpack a .gz on the way, and then it arrives as text already.
  if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return bytes;
  const plain = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(plain).arrayBuffer());
}

const text = (bytes) => new TextDecoder().decode(bytes);

function manifest(raw) {
  if (raw.format !== FORMAT) throw new Unreadable("format", raw.format);
  return {
    release: raw.release,
    stage: raw.stage,
    engine: raw.engine,
    profile: raw.profile,
    builtAt: raw.built_at,
    languages: raw.languages,
    layers: raw.layers,
    months: raw.fame_months,
    counts: Object.entries(raw.counts).map(([layer, count]) => ({ layer, count })),
    pools: Object.entries(raw.pools).map(([name, pool]) => ({
      name,
      layer: pool.layer,
      purpose: pool.purpose,
      items: pool.items,
    })),
    hash: raw.content_hash,
  };
}

function thing(raw) {
  const parts = raw.fame_parts;
  return {
    id: raw.id,
    kind: raw.kind,
    category: raw.category,
    regions: raw.regions,
    fame: raw.fame,
    parts: { views: parts.views, affinity: parts.affinity, home: parts.home, raw: parts.raw },
    names: Object.entries(raw.names).map(([language, held]) => ({
      language,
      name: held.name,
      accept: held.accept ?? [],
    })),
  };
}

const plain = (row) => JSON.parse(row);

// `read(path)` gives the bytes of one file of the folder. The tests pass a `parse` that notes which
// fields are read.
export async function readAbout(read, parse = plain) {
  return manifest(parse(text(await read("manifest.json")), "manifest.json"));
}

// The things come back in the file's order, which is the order of fame.
export async function openRelease(read, parse = plain) {
  const whole = async (path) => parse(text(await read(path)), path);
  const lines = async (path) => {
    const rows = text(await unpacked(await read(path))).split("\n");
    return rows.filter(Boolean).map((row) => parse(row, path));
  };
  const about = await readAbout(read, parse);
  const [things, changes, credits, ...pools] = await Promise.all([
    lines("things.jsonl.gz"),
    whole("changes.json"),
    whole("credits.json"),
    ...about.pools.map((pool) => lines(`pools/${pool.name}.jsonl.gz`)),
  ]);
  return {
    about,
    things: things.map(thing),
    changes: {
      previous: changes.previous,
      added: changes.added,
      changed: changes.changed,
      removed: changes.removed,
    },
    credits: credits.map((credit) => ({ source: credit.source, licence: credit.licence, url: credit.url })),
    pools: about.pools.map((pool, at) => ({
      ...pool,
      rows: pools[at].map((row) => ({ item: row.item, weight: row.weight })),
    })),
  };
}
