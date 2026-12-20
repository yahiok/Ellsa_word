"""Render a contact sheet of card edge cases for design QA.

Dev-only: writes previews to mockups/card-previews/ (git-ignored by
convention, not part of the bot). Run from the repo root:

    python scripts/preview_card.py          # synthetic edge cases
    python scripts/preview_card.py --real   # also fetch today's real words
"""
import argparse
from pathlib import Path
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import card

OUT_DIR = Path("mockups/card-previews")

SHORT_DEF = "Finding valuable things not sought for."
TYPICAL_DEF = "Showing no pity or compassion for others; having no pity."
LONG_DEF = (
    "Of, relating to, or being a situation in which an unlikely but "
    "fortunate discovery is made while looking for something else entirely; "
    "the faculty or phenomenon of finding valuable or agreeable things "
    "not sought for, especially when the discovery is made by accident "
    "or through a chain of unexpected events."
)
VERY_LONG_DEF = (
    "A hypothetical condition of indefinite duration that is nevertheless "
    "experienced as brief, in which the passage of time is perceived as "
    "disproportionately rapid relative to the number of events remembered; "
    "used especially of the interval between anticipation and recollection, "
    "when attention is divided among many competing demands and the ordinary "
    "markers by which one estimates duration are absent, so that a period "
    "which measurably occupied several hours is recalled as though it had "
    "scarcely begun before it ended. "
) * 2

BASE_MW = {
    "word": "serendipity",
    "pronunciation": "\u02ccser-\u0259n-\u02c8di-p\u0259-t\u0113",
    "definition": SHORT_DEF,
    "examples": ["A fortunate stroke of serendipity."],
    "link": "https://www.merriam-webster.com/word-of-the-day/serendipity-2026-12-20",
    "date": "Sunday, December 20, 2026",
}
BASE_OX = {
    "word": "ephemeral",
    "definition": "Lasting for a very short time.",
    "link": "https://corp.oup.com/",
}

CASES = {
    "01-short": (BASE_MW, BASE_OX),
    "02-typical": (
        {**BASE_MW, "word": "ruthless", "pronunciation": "ROOTH-lus", "definition": TYPICAL_DEF},
        {**BASE_OX, "word": "finna", "definition": "Fixing to; about to."},
    ),
    "03-long-definitions": (
        {**BASE_MW, "word": "serendipity", "definition": LONG_DEF},
        {**BASE_OX, "word": "ephemeral", "definition": LONG_DEF},
    ),
    "04-very-long-definitions": (
        {**BASE_MW, "definition": VERY_LONG_DEF},
        {**BASE_OX, "definition": VERY_LONG_DEF},
    ),
    "05-huge-words": (
        {
            **BASE_MW,
            "word": "floccinaucinihilipilification",
            "pronunciation": "\u02ccfl\u0252k-s\u026a-\u02ccn\u0254\u02d0-s\u026a-\u02ccn\u026a-h\u026a-l\u026a-\u02ccp\u026a-l\u0259-f\u0259-\u02c8k\u026a-sh\u0259n",
            "definition": "The estimation of something as valueless.",
            "examples": [],
        },
        {
            **BASE_OX,
            "word": "pneumonoultramicroscopicsilicovolcanoconiosis",
            "definition": "A lung disease caused by inhaling very fine silica dust.",
        },
    ),
    "06-merriam-webster-only": (BASE_MW, None),
    "07-oxford-only": (None, BASE_OX),
    "08-html-and-entities": (
        {
            **BASE_MW,
            "definition": "Having <no> pity &amp; no mercy; see <i>ruthless</i>.",
            "examples": ['The <i>ruthless</i> wind &amp; rain battered the coast.'],
        },
        {**BASE_OX, "definition": "Lasting for a <b>very</b> short time &mdash; fleeting."},
    ),
    "09-unicode": (
        {
            **BASE_MW,
            "word": "na\u00efvet\u00e9",
            "pronunciation": "n\u00e4-\u0113v-\u02c8t\u0101",
            "definition": "The quality of being na\u00efve \u2014 innocent simplicity.",
            "examples": ["\u201cA charming na\u00efvet\u00e9.\u201d"],
        },
        {**BASE_OX, "word": "d\u00e9j\u00e0 vu", "definition": "The illusion of having experienced something before."},
    ),
    "10-empty-fields": (
        {**BASE_MW, "word": "quiet", "pronunciation": None, "definition": "", "examples": []},
        {**BASE_OX, "word": "stillness", "definition": ""},
    ),
}


def real_pair():
    """Fetch today's real words using the bot's own parsers."""
    import main

    mw = ox = None
    try:
        mw = main.fetch_merriam_webster()
    except Exception as e:
        print(f"real MW fetch failed: {e}")
    try:
        ox = main.fetch_oxford()
    except Exception as e:
        print(f"real Oxford fetch failed: {e}")
    return mw, ox


def report(name, mw, ox):
    png = card.render_card(mw, ox, date_label="December 20, 2026")
    (OUT_DIR / f"{name}.png").write_bytes(png)
    metrics = card.layout_metrics(mw, ox, date_label="December 20, 2026")
    print(
        f"{name:26} scale={metrics['scale']:.2f} "
        f"def-lines={metrics['definition_lines']} "
        f"fits={metrics['fits']} truncated={metrics['truncated']} "
        f"right={metrics['max_text_right']:.0f} "
        f"main={metrics['main_height']:.0f}/{metrics['available']:.0f} "
        f"png={len(png) // 1024}KB"
    )


def main_cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--real", action="store_true", help="also render today's live words")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, (mw, ox) in CASES.items():
        report(name, mw, ox)
    if args.real:
        mw, ox = real_pair()
        if mw or ox:
            report("11-real-data", mw, ox)
    print(f"\nPreviews in {OUT_DIR}")


if __name__ == "__main__":
    main_cli()
