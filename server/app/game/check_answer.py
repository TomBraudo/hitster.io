"""Typo-tolerant check of a typed title and artist."""

import re
import unicodedata
from collections.abc import Iterable

from rapidfuzz.distance import OSA

BRACKETS = re.compile(r"\([^)]*\)|\[[^\]]*\]")
FEATURING = re.compile(r"\s[(\[]?(?:feat|ft|featuring)\b.*", re.IGNORECASE)
ARTIST_SEPARATOR = re.compile(r"\s*(?:,|&|\+|\band\b)\s*", re.IGNORECASE)
# Letters that don't split into a plain letter plus an accent.
PLAIN_LETTERS = str.maketrans({"ø": "o", "æ": "ae", "œ": "oe", "ł": "l", "đ": "d", "ð": "d", "þ": "th"})


def _simplify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.casefold().translate(PLAIN_LETTERS))
    text = "".join(c for c in text if not unicodedata.combining(c)).replace("&", " and ")
    text = re.sub(r"^\W*the\s+(?=\w)", "", text)
    return "".join(c for c in text if c.isalnum())


def _forms(text: str) -> set[str]:
    """The text with bracketed parts removed, and with them kept."""
    text = FEATURING.sub("", text)
    return {_simplify(BRACKETS.sub(" ", text)), _simplify(text)} - {""}


def _close(typed: str, expected: str) -> bool:
    # A wrong digit is a different answer, not a typo.
    if re.findall(r"\d", typed) != re.findall(r"\d", expected):
        return False
    allowed = 0 if len(expected) <= 3 else max(1, len(expected) // 5)
    return OSA.distance(typed, expected) <= allowed


def matches(typed: str, accepted: Iterable[str]) -> bool:
    typed_forms = _forms(typed)
    return any(_close(t, e) for name in accepted for e in _forms(name) for t in typed_forms)


def artist_matches(typed: str, accepted: Iterable[str]) -> bool:
    accepted = list(accepted)
    if matches(typed, accepted):
        return True
    # Several artists are fine if every one is right, so listing guesses doesn't work.
    parts = [part for part in ARTIST_SEPARATOR.split(typed) if part.strip()]
    return len(parts) > 1 and all(matches(part, accepted) for part in parts)
