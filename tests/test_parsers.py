"""Offline parser tests.

These run against captured fixtures (tests/fixtures/), so they never touch
the network. Refresh the fixtures by hand if either site changes shape.
"""

from datetime import date
from pathlib import Path

import pytest

import main

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return (FIXTURES / name).read_bytes()


# ---------- Merriam-Webster ----------

def test_parse_merriam_webster_from_fixture():
    mw = main.parse_merriam_webster(load("mw_feed.xml"))

    assert mw["word"] == "ruthless"
    assert mw["pronunciation"] == "ROOTH-lus"
    assert mw["definition"] == "having no pity"
    assert mw["link"].endswith("ruthless-2026-11-20")
    assert mw["date"] == "Friday, November 20, 2026"

    # MW's own "// ..." example sentence, with <em> preserved as <i>.
    assert len(mw["examples"]) == 1
    assert "<i>ruthless</i>" in mw["examples"][0]
    assert not mw["examples"][0].startswith("//")

    # The quoted "Examples:" section, which the feed nests inside another <p>.
    assert mw["in_context"].startswith('"One of Shakespeare')
    assert "<i>The Daily Gazette</i>" in mw["in_context"]


def test_render_inline_escapes_html_but_keeps_emphasis():
    soup = main.BeautifulSoup("<p>Tom &amp; Jerry &lt;3 <em>cat</em></p>", "html.parser")
    out = main.render_inline(soup.find("p"))

    assert "&amp;" in out
    assert "&lt;3" in out
    assert "<i>cat</i>" in out
    assert "<3" not in out


# ---------- Oxford ----------

def test_parse_oxford_from_fixture():
    ox = main.parse_oxford(load("oxford.html").decode("utf-8"), today=date(2026, 11, 20))

    assert ox["word"] == "finna"
    assert "Fixing to" in ox["definition"]
    assert ox["date"] == "2026-11-20"
    assert ox["link"] == main.OXFORD_URL


def test_parse_oxford_rejects_a_stale_page():
    with pytest.raises(ValueError, match="stale"):
        main.parse_oxford(load("oxford.html").decode("utf-8"), today=date(2026, 11, 21))


def test_parse_oxford_raises_when_block_is_missing():
    with pytest.raises(ValueError, match="Couldn't find"):
        main.parse_oxford("<html><body>nope</body></html>", today=date(2026, 11, 20))


def test_parse_oxford_prefers_the_slide_dated_today():
    html = """
    <div class="word-of-the-day-container"><div class="swiper-wrapper">
      <div class="swiper-slide">
        <div class="date">November 19, 2026</div>
        <div class="word">yesterday</div>
        <div class="definition">stale</div>
      </div>
      <div class="swiper-slide">
        <div class="date">November 20, 2026</div>
        <div class="word">today</div>
        <div class="definition">current</div>
      </div>
    </div></div>
    """

    ox = main.parse_oxford(html, today=date(2026, 11, 20))
    assert ox["word"] == "today"


# ---------- message formatting ----------

def _mw(**overrides):
    mw = {
        "word": "ruthless",
        "pronunciation": "ROOTH-lus",
        "definition": "having <no> pity & none",
        "link": "https://example.com/ruthless-2026-11-20",
        "examples": ["a & b"],
        "in_context": None,
        "date": "Friday, November 20, 2026",
    }
    mw.update(overrides)
    return mw


def _ox(**overrides):
    ox = {
        "word": "finna",
        "definition": "about to",
        "link": main.OXFORD_URL,
        "date": "2026-11-20",
    }
    ox.update(overrides)
    return ox


def test_format_message_escapes_content_and_keeps_links():
    msg = main.format_message(_mw(), _ox())

    assert "&lt;no&gt;" in msg
    assert "&amp;" in msg
    assert '<a href="https://example.com/ruthless-2026-11-20">Full entry</a>' in msg
    assert "finna" in msg
    assert len(msg) <= main.MAX_MESSAGE_LEN


def test_format_message_drops_extras_before_truncating():
    msg = main.format_message(_mw(examples=["x" * 3000]), _ox())

    assert len(msg) <= main.MAX_MESSAGE_LEN
    assert "Full entry" in msg  # the important parts survive


def test_format_message_never_leaves_an_open_tag():
    msg = main.format_message(_mw(definition="d" * 5000), None)

    assert len(msg) <= main.MAX_MESSAGE_LEN
    for tag in ("a", "i", "b"):
        assert msg.count(f"<{tag}") <= msg.count(f"</{tag}>")


def test_truncate_html_closes_open_tags():
    out = main._truncate_html("<b>hello <i>world</i> and more", 12)

    assert out.startswith("<b>hello")
    assert out.count("<b") == out.count("</b>")
    assert out.count("<i") == out.count("</i>")


# ---------- duplicate-post guard ----------

def test_send_key_uses_the_word_date():
    link = {"link": "https://www.merriam-webster.com/word-of-the-day/ruthless-2026-11-20"}
    assert main.send_key(link) == "2026-11-20"


def test_send_key_falls_back_to_today_without_merriam_webster():
    assert main.send_key(None) == main.today_local().isoformat()


# ---------- failure classification ----------

@pytest.mark.parametrize(
    "status_code, description, expected",
    [
        (403, "Forbidden: bot was blocked by the user", "gone"),
        (403, "Forbidden: bot was kicked from the group chat", "gone"),
        (400, "Bad Request: chat not found", "gone"),
        (400, "Bad Request: group chat was upgraded to a supergroup chat", "migrate"),
        (403, "Forbidden: not enough rights to send text messages to the chat", "error"),
        (400, "Bad Request: message is too long", "error"),
        (500, "Internal Server Error", "error"),
    ],
)
def test_classify_failure(status_code, description, expected):
    assert main._classify_failure(status_code, description) == expected


# ---------- state ----------

def test_state_roundtrip(tmp_path, monkeypatch):
    path = tmp_path / "chats.json"
    monkeypatch.setattr(main, "CHATS_FILE", str(path))

    assert main.load_state() == main.default_state()

    state = {"chat_ids": [1, 2], "last_update_id": 5, "last_sent_date": "2026-11-20"}
    main.save_state(state)

    assert main.load_state() == state
    assert not (tmp_path / "chats.json.tmp").exists()


def test_load_state_repairs_missing_keys(tmp_path, monkeypatch):
    path = tmp_path / "chats.json"
    path.write_text('{"chat_ids": [7]}', encoding="utf-8")
    monkeypatch.setattr(main, "CHATS_FILE", str(path))

    state = main.load_state()
    assert state["chat_ids"] == [7]
    assert state["last_update_id"] == 0
    assert state["last_sent_date"] is None


def test_load_state_refuses_corrupt_json(tmp_path, monkeypatch):
    path = tmp_path / "chats.json"
    path.write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(main, "CHATS_FILE", str(path))

    with pytest.raises(RuntimeError, match="Refusing to start from an empty chat list"):
        main.load_state()


def test_load_state_refuses_conflict_markers(tmp_path, monkeypatch):
    path = tmp_path / "chats.json"
    path.write_text(
        "<<<<<<< Updated upstream\n{}\n=======\n{}\n>>>>>>> Stashed changes\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(main, "CHATS_FILE", str(path))

    with pytest.raises(RuntimeError, match="Refusing to start from an empty chat list"):
        main.load_state()
