import re
import unicodedata

from trivium.things.facts import ThingFacts

# A note counts only after a space: the bracket in "F(x)" is part of the name.
NOTE = re.compile(r"\s+\([^()]*\)$")


def clean_title(title: str) -> str:
    """A page title as a name: spaces for underscores, and no bracketed note at the end."""
    return NOTE.sub("", title.replace("_", " ").strip())


def script(text: str) -> str:
    """The script of the text's first letter, as Unicode names it: "ARABIC", "LATIN". Empty with no letter."""
    letter = next((ch for ch in text if ch.isalpha()), None)
    return unicodedata.name(letter, "").split(" ")[0] if letter else ""


def name_in(thing: ThingFacts, lang: str, title: str | None) -> dict | None:
    """The thing's name in a language and the other spellings to accept, or None when it has no name there."""
    name = clean_title(title or "") or thing.labels.get(lang)
    if not name:
        return None
    # A shared label or alias belongs to no language. It is a spelling only where the script is the name's.
    shared = [thing.labels.get("mul"), *thing.aliases.get("mul", [])]
    spellings = [
        thing.labels.get(lang),
        *thing.aliases.get(lang, []),
        *(spelling for spelling in shared if spelling and script(spelling) == script(name)),
    ]
    return {"name": name, "accept": [s for s in dict.fromkeys(spellings) if s and s != name]}
