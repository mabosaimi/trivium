// Finds the releases, follows the address, and hands each view what it draws from.
// A route is #/<profile>/<view>/<id>?q=&category=&kind=, so any screen can be linked to.
import { fill, h } from "./dom.js";
import { listOf } from "./model.js";
import { FORMAT, Unreadable, openRelease, readAbout } from "./release.js";
import { ownName, speak } from "./strings.js";
import { about, changes, panes, play } from "./views.js";

const VIEWS = { changes, play, about };
const TABS = ["things", "changes", "play", "about"];
const ASKED = ["q", "category", "kind"];
const top = document.querySelector("header");
const main = document.querySelector("main");
const foot = document.querySelector("footer");
const wide = matchMedia("(min-width: 56rem)");

// The folders to look in: the one an address names with ?release=, or else those the page lists.
// Only this site's own: a release is read from beside the page, never from another host.
function folders() {
  const here = new URL(location.href);
  const listed = document.querySelector('meta[name="trivium:releases"]').content.split(/\s+/);
  const asked = here.searchParams.get("release");
  return (asked ? [asked] : listed)
    .filter(Boolean)
    .map((folder) => new URL(folder.endsWith("/") ? folder : `${folder}/`, here))
    .filter((folder) => folder.origin === here.origin);
}

// Reads a folder's files, each once.
function reader(folder) {
  const held = new Map();
  const fetched = async (path) => {
    const reply = await fetch(new URL(path, folder));
    if (!reply.ok) throw new Unreadable("missing", reply.url);
    return new Uint8Array(await reply.arrayBuffer());
  };
  return (path) => {
    if (!held.has(path)) held.set(path, fetched(path));
    return held.get(path);
  };
}

function decoded(part) {
  try {
    return decodeURIComponent(part);
  } catch {
    return part;
  }
}

function route() {
  const [path, query = ""] = location.hash.replace(/^#\/?/, "").split("?");
  const [profile = "", view = "", ...id] = path.split("/").map(decoded);
  const asked = new URLSearchParams(query);
  const at = { profile, view: [...TABS, "thing"].includes(view) ? view : "things", id: id.join("/") };
  if (at.view === "thing" && !at.id) at.view = "things";
  if (at.view !== "thing") at.id = "";
  for (const name of ASKED) at[name] = asked.get(name) ?? "";
  return at;
}

function address({ profile, view = "things", id = "", ...asked }) {
  const path = [profile, ...(view === "things" ? [] : [view]), ...(view === "thing" ? [id] : [])];
  const readable = path.map((part) => encodeURIComponent(part).replaceAll("%3A", ":")).join("/");
  const given = ASKED.filter((name) => asked[name]).map((name) => [name, asked[name]]);
  const query = String(new URLSearchParams(given));
  return `#/${readable}${query ? `?${query}` : ""}`;
}

const link = (over) => address({ ...route(), ...over });

function failed(ui, error) {
  const say = ui.say;
  const why = !("DecompressionStream" in globalThis)
    ? say.oldBrowser
    : error.why === "format"
      ? say.format(FORMAT, error.detail)
      : error.why === "missing"
        ? say.missing
        : say.broken;
  // A format needs no more said. For the rest, the address or the fault helps whoever set the page up.
  const more = error.why !== "format" && String(error.detail ?? error.message ?? error);
  fill(
    main,
    h(
      "article",
      { class: "page" },
      h("h1", { tabindex: "-1" }, say.title),
      h("p", {}, why),
      more && h("p", { class: "note", dir: "ltr" }, more),
    ),
  );
}

const looked = await Promise.all(
  folders().map(async (folder) => {
    const read = reader(folder);
    try {
      return { read, about: await readAbout(read) };
    } catch (error) {
      return { error };
    }
  }),
);
const places = looked.filter((place) => place.about);
// A list is named by its language in that language, or by its profile when two would share a name.
for (const place of places) {
  const own = ownName(place.about.languages[0]);
  const shared = places.filter((other) => ownName(other.about.languages[0]) === own).length > 1;
  place.label = shared ? place.about.profile : own;
}

function preferred() {
  const spoken = navigator.languages.map((tag) => tag.split("-")[0]);
  const speaks = (language) => places.filter((place) => place.about.languages.includes(language));
  return spoken.flatMap(speaks)[0] ?? places[0];
}

// What is on screen: the route the frame was drawn for, its view, the list's panes, the view's keys.
let seen = { where: "", view: "" };
let pane = null;
let current = null;
let settled = false;

function frame(place, at, ui) {
  const say = ui.say;
  const { profile } = place.about;
  document.documentElement.lang = ui.code;
  document.documentElement.dir = say.dir;
  const tab = (view) => {
    const here = view === at.view || (view === "things" && at.view === "thing");
    return h("a", { href: address({ profile, view }), "aria-current": here && "page" }, say[view]);
  };
  const other = (held) => {
    const there = address({ profile: held.about.profile, view: at.view, id: at.id });
    const shown = { href: there, lang: held.about.languages[0], "aria-current": held === place && "true" };
    return h("a", shown, held.label);
  };
  fill(
    top,
    h("button", { type: "button", class: "skip", onclick: () => main.focus() }, say.skip),
    h("a", { class: "brand", href: address({ profile }) }, say.title),
    places.length > 1 && h("nav", { class: "lists", "aria-label": say.list }, places.map(other)),
    h("nav", { class: "views", "aria-label": say.title }, TABS.map(tab)),
  );
  const stamp = say.stamp(profile, ui.number(place.about.release), ui.day(place.about.builtAt));
  fill(foot, h("a", { href: address({ profile, view: "about" }) }, stamp));
}

async function show() {
  const at = route();
  const place = places.find((held) => held.about.profile === at.profile);
  if (!place) {
    location.replace(address({ profile: preferred().about.profile }));
    return;
  }
  const ui = speak(place.about.languages[0]);
  // A thing opens inside the view of things, so going to one is no change of view.
  const view = at.view === "thing" ? "things" : at.view;
  const now = { where: `${at.profile} ${at.view} ${at.id}`, view: `${at.profile} ${view}` };
  const turned = now.view !== seen.view;
  if (now.where !== seen.where) frame(place, at, ui);
  seen = now;
  if (!place.list) {
    fill(main, h("p", { class: "note", role: "status" }, ui.say.reading));
    place.list = openRelease(place.read).then((release) => listOf(release, [ui.code]));
  }
  let list;
  try {
    list = await place.list;
  } catch (error) {
    place.list = null;
    if (address(route()) === address(at)) failed(ui, error);
    return;
  }
  // A later move took over while this one read.
  if (address(route()) !== address(at)) return;
  const ctx = { list, ui, link, amend, wide: () => wide.matches };
  let heading;
  if (view === "things") {
    if (pane?.list !== list) {
      pane = panes(ctx);
      (globalThis.requestIdleCallback ?? setTimeout)(() => list.prepare());
    }
    if (!pane.node.isConnected) fill(main, pane.node);
    pane.show(at);
    current = pane;
    heading = at.id ? pane.node.querySelector(".detail [tabindex]") : pane.heading;
  } else {
    current = VIEWS[view](ctx);
    fill(main, current.node);
    heading = main.querySelector("h1");
  }
  const shown = at.id ? list.detail(at.id)?.thing.name : ui.say[view];
  document.title = shown ? `${shown} · ${ui.say.title}` : ui.say.title;
  // After a move between views the reader is taken to the new one. Not on arrival, nor while typing.
  if (settled && turned) {
    window.scrollTo(0, 0);
    heading.focus({ preventScroll: true });
  }
  settled = true;
}

// While typing, the address follows without a new step in the history.
function amend(over) {
  history.replaceState(null, "", link(over));
  show();
}

if (places.length) {
  history.scrollRestoration = "manual";
  addEventListener("hashchange", show);
  document.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.target.closest("input, select, textarea")) return;
    current?.key?.(event);
  });
  show();
} else {
  const wrong = looked.find((place) => place.error.why === "format") ?? looked[0];
  failed(speak("en"), wrong?.error ?? new Unreadable("missing", location.href));
}
