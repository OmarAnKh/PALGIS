"""Small text helpers shared by the PCBS and Docs servers.

normalize() makes Arabic and English text easier to compare:
  - removes Arabic diacritics (tashkeel) and tatweel (ـ)
  - unifies أ / إ / آ -> ا , ة -> ه , ى -> ي
  - lowercases English and collapses spaces

We use the normalised text ONLY for searching and matching.
The original text is always kept for display.
"""
import re

# Arabic diacritics: fathatan .. sukun, superscript alef, Quranic marks
_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭ]")
_TATWEEL = "ـ"


def normalize(text: str) -> str:
    """Return a simplified version of `text` for matching (not for display)."""
    if text is None:
        return ""
    text = str(text)
    text = _DIACRITICS.sub("", text)
    text = text.replace(_TATWEEL, "")
    text = re.sub("[أإآ]", "ا", text)
    text = text.replace("ة", "ه").replace("ى", "ي")
    text = text.lower()
    text = re.sub(r"[\-_،,]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Arabic article prefixes removed for keyword search only (longest first)
_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال")


def light_stem(token: str) -> str:
    """Very light Arabic stemming so different forms of a word match in keyword search:
    «الارتدادات», «للارتداد», «ارتداد» -> «ارتداد». Removes one article prefix and the plural «ات»,
    only when at least 3 letters remain. English words are not changed."""
    for prefix in _PREFIXES:
        if token.startswith(prefix) and len(token) - len(prefix) >= 3:
            token = token[len(prefix):]
            break
    if token.endswith("ات") and len(token) >= 5:
        token = token[:-2]
    return token


def tokenize(text: str) -> list[str]:
    """Split normalised text into word tokens (used for BM25 keyword search), lightly stemmed."""
    return [light_stem(t) for t in re.findall(r"\w+", normalize(text))]
