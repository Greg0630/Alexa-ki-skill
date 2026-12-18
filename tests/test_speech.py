"""Tests für die Textaufbereitung."""

from custom_components.alexa_ki import speech


def test_wants_detail():
    assert speech.wants_detail("Erklär das ausführlich")
    assert speech.wants_detail("genauer bitte")
    assert not speech.wants_detail("Wie hoch ist die Zugspitze?")


def test_is_goodbye():
    for text in ("Danke", "danke schön", "Tschüss!", "stopp", "Das war's"):
        assert speech.is_goodbye(text), text
    assert not speech.is_goodbye("Danke, und wie hoch ist der Mont Blanc?")


def test_clean_removes_markdown_and_links():
    raw = "**Fett** und [Link](https://x.de) siehe https://y.de\n- Punkt eins\n- Punkt zwei"
    assert speech.clean(raw) == "Fett und Link siehe Punkt eins Punkt zwei"


def test_shorten_keeps_short_text():
    assert speech.shorten("Kurz.", 100) == "Kurz."


def test_shorten_cuts_at_sentence_end():
    text = "Erster Satz ist da. Zweiter Satz ist auch da. Dritter Satz ist viel zu lang für das Limit."
    assert speech.shorten(text, 50) == "Erster Satz ist da. Zweiter Satz ist auch da."


def test_shorten_cuts_at_word_without_sentence_end():
    text = "Ein sehr langer Satz ohne Punkt der einfach immer weiter geht und weiter"
    out = speech.shorten(text, 30)
    assert out.endswith(" …")
    assert len(out) <= 32


def test_shorten_ignores_decimal_points():
    text = "Der Wert liegt bei 2.5 Prozent und steigt weiter an, sagen viele Fachleute heute"
    out = speech.shorten(text, 40)
    assert "2.5" in out or out.endswith(" …")
