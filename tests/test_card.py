"""Card rendering tests.

The layout is measured without drawing the artwork, so these cover the
real risk -- dictionary entries of wildly different lengths overflowing
the card -- without needing to inspect a screenshot.
"""
import io
from datetime import date
from pathlib import Path

import pytest
from PIL import Image

import card
import main

FIXTURES = Path(__file__).parent / "fixtures"

SHORT_DEF = "Finding valuable things not sought for."
TYPICAL_DEF = "Showing no pity or compassion for others; having no pity."
LONG_DEF = (
    "Of, relating to, or being a situation in which an unlikely but "
    "fortunate discovery is made while looking for something else entirely; "
    "the faculty or phenomenon of finding valuable or agreeable things "
    "not sought for, especially when the discovery is made by accident "
    "or through a chain of unexpected events."
)
VERY_LONG_DEF = LONG_DEF * 6


def mw(**overrides):
    entry = {
        "word": "serendipity",
        "pronunciation": "\u02ccser-\u0259n-\u02c8di-p\u0259-t\u0113",
        "definition": SHORT_DEF,
        "examples": ["A fortunate stroke of serendipity."],
        "link": "https://www.merriam-webster.com/word-of-the-day/serendipity-2026-12-20",
        "date": "Sunday, December 20, 2026",
    }
    entry.update(overrides)
    return entry


def ox(**overrides):
    entry = {
        "word": "ephemeral",
        "definition": "Lasting for a very short time.",
        "link": "https://corp.oup.com/",
        "date": "2026-12-20",
    }
    entry.update(overrides)
    return entry


def assert_inside_the_card(metrics):
    assert metrics["fits"], metrics
    assert metrics["main_top"] >= card.PAD_TOP + card.HEADER_H - 0.5
    assert metrics["main_bottom"] <= metrics["footer_top"] + 0.5
    assert metrics["max_text_right"] <= card.WIDTH - card.PAD_X + 0.5


@pytest.mark.parametrize(
    "definition",
    [SHORT_DEF, TYPICAL_DEF, LONG_DEF, VERY_LONG_DEF, "word " * 2000],
    ids=["short", "typical", "long", "very-long", "absurd"],
)
def test_definitions_of_every_length_fit(definition):
    metrics = card.layout_metrics(mw(definition=definition), ox(definition=definition))
    assert_inside_the_card(metrics)


def test_absurd_definitions_are_ellipsized_not_overflowed():
    metrics = card.layout_metrics(mw(definition="word " * 2000), ox(definition="word " * 2000))
    assert metrics["truncated"]


def test_renders_a_png_of_the_expected_size():
    png = card.render_card(mw(), ox())
    assert png.startswith(b"\x89PNG")
    assert Image.open(io.BytesIO(png)).size == (card.WIDTH, card.HEIGHT)


def test_long_word_is_shrunk_to_fit():
    metrics = card.layout_metrics(
        mw(word="floccinaucinihilipilification", pronunciation=None), ox()
    )
    assert_inside_the_card(metrics)


def test_unbroken_definition_token_wraps():
    metrics = card.layout_metrics(mw(definition="https://example.com/" + "a" * 400), ox())
    assert_inside_the_card(metrics)


def test_html_and_entities_are_plain_text_on_the_card():
    metrics = card.layout_metrics(
        mw(definition="Having <no> pity &amp; no mercy; see <i>ruthless</i>."),
        ox(definition="Lasting for a <b>very</b> short time &mdash; fleeting."),
    )
    joined = " ".join(metrics["text"])
    assert "<" not in joined
    assert "&amp;" not in joined
    assert "&mdash;" not in joined


@pytest.mark.parametrize("missing", ["mw", "ox"], ids=["no-merriam-webster", "no-oxford"])
def test_one_missing_source_still_renders(missing):
    pair = (None, ox()) if missing == "mw" else (mw(), None)
    assert_inside_the_card(card.layout_metrics(*pair))
    assert card.render_card(*pair).startswith(b"\x89PNG")


def test_both_sources_missing_still_renders():
    metrics = card.layout_metrics(None, None)
    assert_inside_the_card(metrics)
    assert card.render_card(None, None).startswith(b"\x89PNG")


def test_real_captured_entries_render():
    """The same live-captured fixtures the parser tests use."""
    mw_entry = main.parse_merriam_webster((FIXTURES / "mw_feed.xml").read_bytes())
    ox_entry = main.parse_oxford(
        (FIXTURES / "oxford.html").read_text(encoding="utf-8"),
        today=date(2026, 11, 20),
    )

    metrics = card.layout_metrics(mw_entry, ox_entry)
    assert_inside_the_card(metrics)
    assert metrics["definition_lines"] == [1, 1]
    assert card.render_card(mw_entry, ox_entry).startswith(b"\x89PNG")
