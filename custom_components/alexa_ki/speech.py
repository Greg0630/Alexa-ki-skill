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

_CONTINUE = {
    "weiter",
    "weiter bitte",
    "bitte weiter",
    "und weiter",
    "lies weiter",
    "mach weiter",
    "erzähl weiter",
    "weiterlesen",
    "weiter lesen",
    "mehr",
    "noch mehr",
}

# „Schick mir das“, „Sende die Antwort aufs Handy“ … – nur ganze Sätze, damit
# „Schick mir ein Rezept für …“ weiter an die KI geht.
_SEND = re.compile(
    r"^(bitte )?(schick|schicke|sende|send)( (mir|uns))?( (das|es|die antwort|den text))?"
    r"( (mir|mal|bitte))*( (aufs|auf mein|auf das|ans|an mein|per) (handy|telefon|smartphone))?"
    r"( bitte)?$"
)

_MARKDOWN = re.compile(r"[*_#`>|~]+")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_URL = re.compile(r"https?://\S+")
_SPACE = re.compile(r"\s+")
_SENTENCE_END = re.compile(r"[.!?…](?=\s|$)")


def wants_detail(question: str) -> bool:
    """True, wenn ausdrücklich eine ausführliche Antwort gewünscht ist."""
    q = question.lower()
    return any(word in q for word in _DETAIL_WORDS)


def _normalize(text: str) -> str:
    text = re.sub(r"[^\wäöüß' ]", "", text.lower())
    return _SPACE.sub(" ", text).strip()


def is_goodbye(question: str) -> bool:
    """True, wenn der Satz nur das Gespräch beenden soll."""
    return _normalize(question) in _GOODBYE


def is_continue(question: str) -> bool:
    """True, wenn der Rest der letzten Antwort gewünscht ist („weiter“)."""
    return _normalize(question) in _CONTINUE


def is_send(question: str) -> bool:
    """True, wenn die letzte Antwort aufs Handy soll („schick mir das“)."""
    q = _normalize(question)
    return bool(_SEND.match(q)) and q not in {"schick", "sende", "send"}


def clean(text: str) -> str:
    """Markdown, Links und Aufzählungszeichen für die Sprachausgabe entfernen."""
    text = _LINK.sub(r"\1", text)
    text = _URL.sub("", text)
    text = re.sub(r"^\s*[-•]\s+", "", text, flags=re.MULTILINE)
    text = _MARKDOWN.sub("", text)
    return _SPACE.sub(" ", text).strip()


def take(text: str, max_chars: int) -> tuple[str, str]:
    """In (vorlesen, Rest) teilen: höchstens max_chars, möglichst am Satzende."""
    if len(text) <= max_chars:
        return text, ""
    cut = text[:max_chars]
    # Satzende am vollen Text prüfen, damit „2.5“ an der Schnittgrenze nicht zählt.
    ends = [m.end() for m in _SENTENCE_END.finditer(text) if m.end() <= max_chars]
    if ends and ends[-1] >= max_chars // 3:
        return cut[: ends[-1]].strip(), text[ends[-1] :].strip()
    # Kein Satzende in Reichweite: am letzten Wort kürzen.
    pos = cut.rfind(" ")
    if pos <= 0:
        pos = max_chars
    return text[:pos].rstrip(",;: ") + " …", text[pos:].strip()


def shorten(text: str, max_chars: int) -> str:
    """Auf max_chars kürzen, möglichst am Satzende."""
    return take(text, max_chars)[0]
