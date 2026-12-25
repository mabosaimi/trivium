import unicodedata

TATWEEL = "ـ"
# Arabic letters typed one for another.
SAME_LETTER = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ة": "ه"})


def folded(text: str) -> list[str]:
    """A text's words in order, folded so that case, width, vowel marks, stretching and letter variants make no difference."""
    plain = unicodedata.normalize("NFKC", text).casefold().translate(SAME_LETTER)
    kept = (ch for ch in plain if ch != TATWEEL and not unicodedata.category(ch).startswith("M"))
    return "".join(ch if ch.isalnum() else " " for ch in kept).split()
