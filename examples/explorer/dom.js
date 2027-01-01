const absent = (value) => value === false || value === null || value === undefined;
const kept = (inside) => inside.flat(Infinity).filter((part) => !absent(part));

// Builds an element. Text goes in as text, never as markup: a name in a release is data.
export function h(tag, given = {}, ...inside) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(given)) {
    if (absent(value)) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...kept(inside));
  return node;
}

export function fill(node, ...inside) {
  node.replaceChildren(...kept(inside));
  return node;
}

// A name keeps its own direction inside a line of the other.
export const name = (text) => h("bdi", {}, text);

// The engine's words for kinds and categories are English, whatever the page speaks.
export const word = (slug) => h("span", { lang: "en", dir: "ltr" }, slug.replaceAll("-", " "));
