// What the page draws. A view gets `{ list, ui, link, amend, wide }`: the opened list, the words, a
// link to a route near the one shown, a way to change the address while typing, and whether there is
// room for two panes. It gives back its `node`, and `key` when it answers to keys.
import { fill, h, name, word } from "./dom.js";

// Rows drawn at a time, and how many spellings or regions show before the rest folds away.
const SLICE = 100;
const FEW = 12;

function source(id) {
  const found = /^wd:(Q\d+)$/.exec(id);
  return found && `https://www.wikidata.org/wiki/${found[1]}`;
}

const fact = (term, ...value) => [h("dt", {}, term), h("dd", {}, value)];

// `badge` marks a thing this release added. A list of nothing else leaves it off.
function row({ ui, link }, thing, { current = "", badge = true } = {}) {
  const shown = { href: link({ view: "thing", id: thing.id }), "data-id": thing.id };
  return h(
    "li",
    {},
    h(
      "a",
      { ...shown, "aria-current": thing.id === current && "true" },
      h("span", { class: "place" }, ui.number(thing.place)),
      h("span", { class: "name" }, name(thing.name)),
      h("span", { class: "kind" }, word(thing.kind)),
      badge && thing.fresh && h("span", { class: "fresh" }, ui.say.fresh),
    ),
  );
}

// Short texts side by side. Past the first few they fold away, under a line that counts them.
function chips(texts, rest, chip = name) {
  const item = (text) => h("li", {}, chip(text));
  const some = (from, to) => h("ul", { class: "chips" }, texts.slice(from, to).map(item));
  const folded = h("summary", {}, `${rest}: ${texts.length - FEW}`);
  return [some(0, FEW), texts.length > FEW && h("details", {}, folded, some(FEW))];
}

function card({ list, ui, link }, id) {
  const say = ui.say;
  const found = list.detail(id);
  const back = h("a", { class: "back", href: link({ view: "things", id: "" }) }, say.back);
  if (!found) {
    return h("article", { class: "thing" }, back, h("p", { class: "note", tabindex: "-1" }, say.unknown));
  }
  const { thing } = found;
  const among = ({ place, of }) => say.of(ui.number(place), ui.number(of));
  const near = (term, other) =>
    other && fact(term, h("a", { href: link({ view: "thing", id: other.id }) }, name(other.name)));
  const bar = h("div", { class: "bar", "aria-hidden": "true" }, h("span", {}));
  // Set as a property: the page's content policy refuses a style attribute.
  bar.firstChild.style.inlineSize = `${thing.fame * 100}%`;
  const wikidata = source(thing.id);
  return h(
    "article",
    { class: "thing" },
    back,
    h("h2", { tabindex: "-1" }, name(thing.name)),
    h(
      "p",
      { class: "tags" },
      h("span", {}, word(thing.kind)),
      h("span", {}, word(thing.category)),
      thing.fresh && h("span", { class: "fresh" }, say.freshHere),
    ),
    h(
      "section",
      {},
      h("h3", {}, say.place),
      h("p", { class: "big" }, among({ place: thing.place, of: found.of })),
      bar,
      h(
        "dl",
        {},
        fact(say.inCategory, among(found.inCategory)),
        fact(say.inKind, among(found.inKind)),
        near(say.ahead, found.above),
        near(say.behind, found.below),
      ),
    ),
    h(
      "section",
      {},
      h("h3", {}, say.parts),
      h(
        "dl",
        {},
        fact(say.views, ui.number(thing.parts.views, 1)),
        fact(say.lean, h("span", { dir: "ltr" }, `×${ui.number(2 ** thing.parts.affinity, 2)}`)),
        fact(say.home, thing.parts.home ? say.yes : say.no),
        fact(say.score, ui.number(thing.parts.raw, 3)),
        fact(say.fame, ui.number(thing.fame, 5)),
        found.pools.map((pool) => fact(say.inPool(pool.name, pool.purpose), ui.number(pool.weight, 5))),
      ),
      h("p", { class: "note" }, say.partsNote),
    ),
    thing.names.map((held, at) => {
      // A name in a second language is spelled out, since the heading shows the first alone.
      const other = at > 0 && h("p", {}, `${ui.tongue(held.language)}: `, name(held.name));
      if (!other && !held.accept.length) return null;
      return h("section", {}, h("h3", {}, say.accepted), other, chips(held.accept, say.rest));
    }),
    thing.regions.length > 0 &&
      h("section", {}, h("h3", {}, say.regions), chips(thing.regions.map(ui.region), say.rest)),
    h("section", {}, h("h3", {}, say.ties), h("p", { class: "note" }, say.tiesNote)),
    wikidata && h("p", {}, h("a", { href: wikidata, rel: "noreferrer" }, say.source)),
  );
}

// The list, and the thing open beside it. It outlives a change of route, so typing keeps its place.
export function panes(ctx) {
  const { list, ui, link, amend, wide } = ctx;
  const say = ui.say;
  const state = { q: null, category: null, kind: null, id: "", hits: [], drawn: 0, scrolled: 0 };

  const input = h("input", {
    type: "search",
    placeholder: say.findHint,
    autocomplete: "off",
    spellcheck: "false",
    enterkeyhint: "search",
  });
  const categories = h("select", {});
  const kinds = h("select", {});
  const status = h("p", { class: "status", role: "status" });
  const rows = h("ol", { class: "rows" });
  const more = h("button", { type: "button", class: "more" }, say.more);
  const detail = h("section", { class: "detail" });
  const field = (text, control) => h("label", {}, h("span", {}, text), control);
  const tools = h(
    "form",
    { class: "tools", role: "search" },
    field(say.find, input),
    field(say.category, categories),
    field(say.kind, kinds),
  );
  const heading = h("h1", { class: "unseen", tabindex: "-1" }, say.things);
  const listed = h("section", { class: "list" }, heading, tools, status, rows, more);
  const node = h("div", { class: "panes" }, listed, detail);

  const rowOf = (id) => [...rows.querySelectorAll("a")].find((held) => held.dataset.id === id);

  function choices(select, any, found, chosen) {
    const choice = ({ name: slug, count }) => {
      const shown = `${slug.replaceAll("-", " ")} (${ui.number(count)})`;
      return h("option", { value: slug, selected: slug === chosen }, shown);
    };
    fill(select, h("option", { value: "" }, any), found.map(choice));
  }

  function draw() {
    const next = state.hits.slice(state.drawn, state.drawn + SLICE);
    rows.append(...next.map((thing) => row(ctx, thing, { current: state.id })));
    state.drawn += next.length;
    more.hidden = state.drawn >= state.hits.length;
  }

  function search() {
    state.hits = list.find(state.q, { category: state.category, kind: state.kind });
    state.drawn = 0;
    fill(rows);
    draw();
    const narrowed = state.q.trim() || state.category || state.kind;
    const count = `${narrowed ? say.found : say.all}: ${ui.number(state.hits.length)}`;
    status.textContent = state.hits.length ? count : `${count}. ${say.nothing}`;
  }

  input.addEventListener("input", () => amend({ q: input.value }));
  categories.addEventListener("change", () => amend({ category: categories.value, kind: "" }));
  kinds.addEventListener("change", () => amend({ kind: kinds.value }));
  more.addEventListener("click", draw);
  tools.addEventListener("submit", (event) => {
    event.preventDefault();
    rows.querySelector("a")?.click();
  });
  input.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowDown") return;
    event.preventDefault();
    rows.querySelector("a")?.focus();
  });
  rows.addEventListener("keydown", (event) => {
    const step = { ArrowDown: "nextElementSibling", ArrowUp: "previousElementSibling" }[event.key];
    const from = event.target.closest("li");
    if (!step || !from) return;
    event.preventDefault();
    (from[step]?.querySelector("a") ?? (event.key === "ArrowUp" ? input : more)).focus();
  });

  return {
    node,
    list,
    heading,
    show(at) {
      const was = state.id;
      state.id = at.id;
      // A link can outlive a category or a kind. One this list does not have counts as none.
      const known = (found, slug) => (found.some((held) => held.name === slug) ? slug : "");
      const category = known(list.categories, at.category);
      const kind = known(list.kinds(category), at.kind);
      if (at.q !== state.q || category !== state.category || kind !== state.kind) {
        Object.assign(state, { q: at.q, category, kind });
        if (input.value !== at.q) input.value = at.q;
        choices(categories, say.anyCategory, list.categories, category);
        choices(kinds, say.anyKind, list.kinds(category), kind);
        search();
      }
      rows.querySelector("[aria-current]")?.removeAttribute("aria-current");
      rowOf(at.id)?.setAttribute("aria-current", "true");
      fill(detail, at.id ? card(ctx, at.id) : h("p", { class: "note" }, say.pick));
      node.dataset.open = at.id ? "thing" : "list";
      if (wide() || at.id === was) return;
      // With one pane the thing takes the list's place, and the list's scroll is kept for the way back.
      if (at.id) {
        if (!was) state.scrolled = window.scrollY;
        window.scrollTo(0, 0);
        detail.querySelector("h2, .note").focus({ preventScroll: true });
      } else {
        (rowOf(was) ?? input).focus({ preventScroll: true });
        window.scrollTo(0, state.scrolled);
      }
    },
    key(event) {
      if (event.key !== "/") return;
      event.preventDefault();
      input.focus();
    },
  };
}

export function changes(ctx) {
  const { list, ui } = ctx;
  const say = ui.say;
  const { first, previous, added, removed, changed } = list.changes;
  const release = ui.number(list.about.release);
  const part = (title, count, note, ...inside) =>
    h("section", {}, h("h2", {}, `${title}: ${ui.number(count)}`), h("p", { class: "note" }, note), inside);
  const gone = (id) => {
    const address = source(id);
    if (!address) return h("span", { dir: "ltr" }, id);
    return h("a", { href: address, rel: "noreferrer", dir: "ltr" }, id);
  };
  const fresh = added.map((thing) => row(ctx, thing, { badge: false }));
  const compared = [
    h("p", { class: "note" }, say.since(ui.number(previous))),
    part(say.added, added.length, say.addedNote, h("ol", { class: "rows" }, fresh)),
    part(say.removed, removed.length, say.removedNote, chips(removed, say.rest, gone)),
    part(say.moved, changed, say.movedNote),
  ];
  return {
    node: h(
      "article",
      { class: "page" },
      h("h1", { tabindex: "-1" }, say.changed(release)),
      first ? h("p", {}, say.first(release)) : compared,
    ),
  };
}

// A list's score outlives a look at a thing and the way back.
const tallies = new WeakMap();

export function play({ list, ui, link }) {
  const say = ui.say;
  if (!tallies.has(list)) tallies.set(list, { asked: 0, right: 0 });
  const tally = tallies.get(list);
  const board = h("div", { class: "board" });
  const verdict = h("p", { class: "verdict", role: "status" });
  const next = h("button", { type: "button", class: "more", hidden: true }, say.next);
  const score = h("p", { class: "status" });
  let pair = null;
  let picked = false;

  const keep = () => {
    score.textContent = `${say.tally}: ${say.of(ui.number(tally.right), ui.number(tally.asked))}`;
  };

  function pick(at) {
    if (picked || !pair) return;
    picked = true;
    const better = pair[0].place < pair[1].place ? 0 : 1;
    tally.asked += 1;
    tally.right += at === better ? 1 : 0;
    [...board.children].forEach((choice, index) => {
      const thing = pair[index];
      choice.setAttribute("aria-disabled", "true");
      choice.classList.add(index === better ? "better" : "lesser");
      choice.classList.toggle("picked", index === at);
      const place = h("span", {}, `${say.place} ${ui.number(thing.place)}`);
      const views = h("span", {}, `${ui.number(thing.parts.views)} ${say.monthly}`);
      choice.append(h("span", { class: "shown" }, place, views));
    });
    const open = (thing) => h("a", { href: link({ view: "thing", id: thing.id }) }, name(thing.name));
    const said = h("strong", {}, at === better ? say.right : say.wrong);
    fill(verdict, said, " ", open(pair[0]), " · ", open(pair[1]));
    next.hidden = false;
    next.focus();
    keep();
  }

  function deal() {
    pair = list.pair();
    picked = false;
    fill(verdict);
    next.hidden = true;
    fill(
      board,
      (pair ?? []).map((thing, at) =>
        h(
          "button",
          { type: "button", class: "choice", onclick: () => pick(at) },
          h("span", { class: "name" }, name(thing.name)),
          h("span", { class: "kind" }, word(thing.kind)),
        ),
      ),
    );
  }

  next.addEventListener("click", () => {
    deal();
    board.firstChild.focus();
  });
  deal();
  keep();
  const game = [
    h("p", { class: "note" }, say.whichNote),
    board,
    verdict,
    next,
    score,
    h("p", { class: "note" }, say.keys),
    h("p", { class: "note" }, say.gameNote),
  ];
  return {
    node: h(
      "article",
      { class: "page" },
      h("h1", { tabindex: "-1" }, say.which),
      pair ? game : h("p", {}, say.tooFew),
    ),
    key(event) {
      const at = { 1: 0, 2: 1 }[event.key];
      if (at !== undefined) pick(at);
    },
  };
}

export function about({ list, ui }) {
  const say = ui.say;
  const held = list.about;
  const plain = (text) => h("span", { dir: "ltr" }, text);
  const out = (address, text) => h("a", { href: address, rel: "noreferrer" }, text);
  const months = held.months.map(ui.month);
  const span = months.length > 0 && `${ui.number(months.length)}: ${say.span(months[0], months.at(-1))}`;
  const pool = (one) => {
    const told = [plain(one.name), plain(one.purpose), plain(one.layer), ui.number(one.items)];
    return h("div", {}, told.flatMap((part, at) => (at ? [" · ", part] : [part])));
  };
  const credit = (one) => h("li", {}, out(one.url, one.source), ": ", plain(one.licence));
  return {
    node: h(
      "article",
      { class: "page" },
      h("h1", { tabindex: "-1" }, say.aboutList),
      h(
        "dl",
        {},
        fact(say.profile, plain(held.profile)),
        fact(say.release, ui.number(held.release)),
        fact(say.stage, plain(held.stage)),
        fact(say.built, ui.day(held.builtAt)),
        fact(say.engine, plain(held.engine)),
        fact(say.languages, held.languages.map(ui.tongue).join(", ")),
        fact(say.layers, plain(held.layers.join(", "))),
        span && fact(say.months, span),
        held.counts.map(({ layer, count }) => fact(plain(layer), ui.number(count))),
        fact(say.pools, list.pools.map(pool)),
        fact(say.hash, h("code", { dir: "ltr" }, held.hash)),
      ),
      h("p", { class: "note" }, say.words),
      h("h2", {}, say.ties),
      h("p", {}, say.tiesNote),
      h("h2", {}, say.sources),
      h("ul", {}, list.credits.map(credit)),
      h("h2", {}, say.page),
      h("p", {}, say.pageNote),
      h(
        "p",
        { class: "links" },
        out("https://github.com/mabosaimi/trivium", say.code),
        out("https://huggingface.co/datasets/mabosaimi/trivium", say.dataset),
        out("https://github.com/mabosaimi/trivium/releases", say.releases),
      ),
    ),
  };
}
