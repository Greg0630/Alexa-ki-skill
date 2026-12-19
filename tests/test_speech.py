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


def test_is_continue():
    for text in ("weiter", "Weiter bitte!", "lies weiter", "mehr"):
        assert speech.is_continue(text), text
    assert not speech.is_continue("mehr details zur zugspitze")
    assert not speech.is_continue("wie geht es weiter mit der bahn")


def test_is_send():
    for text in (
        "schick mir das",
        "Schick mir das bitte.",
        "sende die antwort aufs handy",
        "schick es mir",
        "schick mir das aufs handy",
        "bitte schick mir das",
    ):
        assert speech.is_send(text), text
    for text in ("schick", "schick mir ein rezept für pfannkuchen", "was kostet ein handy"):
        assert not speech.is_send(text), text


def test_take_returns_rest():
    text = "Erster Satz ist da. Zweiter Satz ist auch da. Dritter Satz ist viel zu lang für das Limit."
    head, rest = speech.take(text, 50)
    assert head == "Erster Satz ist da. Zweiter Satz ist auch da."
    assert rest == "Dritter Satz ist viel zu lang für das Limit."
    assert speech.take("Kurz.", 100) == ("Kurz.", "")


def test_take_word_cut_keeps_every_word():
    text = "Ein sehr langer Satz ohne Punkt der einfach immer weiter geht und weiter"
    head, rest = speech.take(text, 30)
    assert head.endswith(" …")
    assert f"{head[:-2]} {rest}" == text


def test_take_ignores_decimal_point_at_cut():
    text = "Ein Satz mit Inhalt hier. Der Wert liegt bei 2.5 Prozent heute"
    head, rest = speech.take(text, text.index(".5") + 1)
    assert head == "Ein Satz mit Inhalt hier."
    assert rest.startswith("Der Wert")
