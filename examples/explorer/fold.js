// The engine's folding (src/trivium/things/text.py), so a name is found however it is typed.
const SAME_LETTER = { أ: "ا", إ: "ا", آ: "ا", ٱ: "ا", ى: "ي", ة: "ه" };
const TATWEEL = "ـ";

const variants = new RegExp(`[${Object.keys(SAME_LETTER).join("")}]`, "g");
const dropped = new RegExp(`[${TATWEEL}\\p{M}]`, "gu");
const round = (part) => part.toLowerCase().toUpperCase().toLowerCase();

// JavaScript has no case fold. Lower, upper and lower again is one, but for three cases: a dotless ı
// would gain its dot, a sigma at a word's end stays apart, and Cherokee folds to its capitals.
function caseFolded(text) {
  return text
    .split("ı")
    .map(round)
    .join("ı")
    .replace(/ς/g, "σ")
    .replace(/[\u13f8-\u13fd\uab70-\uabbf]/g, (letter) => letter.toUpperCase());
}

export function folded(text) {
  const plain = caseFolded(text.normalize("NFKC"))
    .replace(variants, (letter) => SAME_LETTER[letter])
    .replace(dropped, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
  return plain ? plain.split(" ") : [];
}
