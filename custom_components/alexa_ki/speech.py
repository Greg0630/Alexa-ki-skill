"""Textaufbereitung für die Sprachausgabe (ohne Home-Assistant-Abhängigkeit)."""

from __future__ import annotations

import re

_DETAIL_WORDS = (
    "ausführlich",
    "genauer",
    "mehr details",
    "im detail",
    "detailliert",
    "erklär mehr",
    "mehr dazu",
)

_GOODBYE = {
    "danke",
    "danke schön",
    "dankeschön",
    "vielen dank",
    "tschüss",
    "tschüs",
    "ciao",
    "stopp",
    "stop",
    "ende",
    "beenden",
    "das wars",
    "das war's",
    "nichts",
    "nein danke",
    "fertig",
}

_MARKDOWN = re.compile(r"[*_#`>|~]+")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_URL = re.compile(r"https?://\S+")
_SPACE = re.compile(r"\s+")
_SENTENCE_END = re.compile(r"[.!?…](?=\s|$)")


def wants_detail(question: str) -> bool:
    """True, wenn ausdrücklich eine ausführliche Antwort gewünscht ist."""
    q = question.lower()
    return any(word in q for word in _DETAIL_WORDS)


def is_goodbye(question: str) -> bool:
    """True, wenn der Satz nur das Gespräch beenden soll."""
    q = re.sub(r"[^\wäöüß' ]", "", question.lower()).strip()
    return q in _GOODBYE


def clean(text: str) -> str:
    """Markdown, Links und Aufzählungszeichen für die Sprachausgabe entfernen."""
    text = _LINK.sub(r"\1", text)
    text = _URL.sub("", text)
    text = re.sub(r"^\s*[-•]\s+", "", text, flags=re.MULTILINE)
    text = _MARKDOWN.sub("", text)
    return _SPACE.sub(" ", text).strip()


def shorten(text: str, max_chars: int) -> str:
    """Auf max_chars kürzen, möglichst am Satzende."""
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    ends = [m.end() for m in _SENTENCE_END.finditer(cut)]
    if ends and ends[-1] >= max_chars // 3:
        return cut[: ends[-1]].strip()
    # Kein Satzende in Reichweite: am letzten Wort kürzen.
    return cut.rsplit(" ", 1)[0].rstrip(",;:") + " …"
