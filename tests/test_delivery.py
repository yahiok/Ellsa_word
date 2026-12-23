"""End-to-end delivery tests: hybrid, image and text modes, and the caption.

The Telegram calls are stubbed, so these never touch the network.
"""
import pytest

import main


def mw():
    return {
        "word": "serendipity",
        "pronunciation": "\u02ccser-\u0259n-\u02c8di-p\u0259-t\u0113",
        "definition": "Finding valuable things not sought for.",
        "examples": ["A fortunate stroke of serendipity."],
        "link": "https://www.merriam-webster.com/word-of-the-day/serendipity-2026-12-20",
        "date": "Sunday, December 20, 2026",
    }


def ox():
    return {
        "word": "ephemeral",
        "definition": "Lasting for a very short time.",
        "link": "https://corp.oup.com/",
        "date": "2026-12-20",
    }


@pytest.fixture
def bot(tmp_path, monkeypatch):
    """main.main() with the network and the chat list stubbed out."""
    monkeypatch.setattr(main, "TELEGRAM_TOKEN", "test-token")
    monkeypatch.setattr(main, "API_URL", "https://telegram.invalid/bottest-token")
    monkeypatch.setattr(main, "CHATS_FILE", str(tmp_path / "chats.json"))
    monkeypatch.setattr(main, "sync_chats", lambda state: None)
    monkeypatch.setattr(main, "fetch_merriam_webster", mw)
    monkeypatch.setattr(main, "fetch_oxford", ox)
    main.save_state({"chat_ids": [42], "last_update_id": 0, "last_sent_date": None})
    return tmp_path


def test_image_mode_sends_the_card(bot, monkeypatch):
    monkeypatch.setattr(main.config, "OUTPUT_MODE", "image")
    sent = []

    def fake_send_photo(chat_id, photo, caption):
        sent.append((chat_id, photo, caption))
        return {"status": "ok", "detail": "", "migrate_to": None}

    monkeypatch.setattr(main, "send_photo", fake_send_photo)
    main.main()

    assert len(sent) == 1
    chat_id, photo, caption = sent[0]
    assert chat_id == 42
    assert photo.startswith(b"\x89PNG")
    assert "Word of the Day" in caption
    assert len(caption) <= 1024
    assert main.load_state()["last_sent_date"] == "2026-12-20"


def test_text_mode_is_the_legacy_fallback(bot, monkeypatch):
    monkeypatch.setattr(main.config, "OUTPUT_MODE", "text")
    sent = []

    def fake_send_message(chat_id, text):
        sent.append((chat_id, text))
        return {"status": "ok", "detail": "", "migrate_to": None}

    monkeypatch.setattr(main, "send_message", fake_send_message)
    main.main()

    assert len(sent) == 1
    assert sent[0][0] == 42
    assert "Merriam-Webster" in sent[0][1]
    assert "Oxford" in sent[0][1]


def test_image_mode_falls_back_to_text_if_rendering_fails(bot, monkeypatch):
    monkeypatch.setattr(main.config, "OUTPUT_MODE", "image")
    sent = []

    def broken_render(*args, **kwargs):
        raise RuntimeError("no fonts today")

    monkeypatch.setattr(main, "send_photo", lambda *a: pytest.fail("must not send a photo"))
    monkeypatch.setattr(main, "send_message", lambda chat_id, text: (
        sent.append((chat_id, text)) or {"status": "ok", "detail": "", "migrate_to": None}
    ))
    # main imports render_card inside main(), so patch it at the source module.
    import card

    monkeypatch.setattr(card, "render_card", broken_render)
    main.main()

    assert len(sent) == 1
    assert "Merriam-Webster" in sent[0][1]


def test_hybrid_mode_uses_full_text_as_caption_when_it_fits(bot, monkeypatch):
    monkeypatch.setattr(main.config, "OUTPUT_MODE", "hybrid")
    sent = []

    def fake_send_photo(chat_id, photo, caption):
        sent.append(("photo", chat_id, photo, caption))
        return {"status": "ok", "detail": "", "migrate_to": None}

    monkeypatch.setattr(main, "send_photo", fake_send_photo)
    monkeypatch.setattr(main, "send_message", lambda *a: pytest.fail(
        "must not send a separate message when the caption fits"
    ))
    main.main()

    expected = main.format_message(mw(), ox())
    assert len(expected) <= main.MAX_CAPTION_LEN
    assert len(sent) == 1
    assert sent[0][0] == "photo"
    assert sent[0][1] == 42
    assert sent[0][2].startswith(b"\x89PNG")
    assert sent[0][3] == expected


def test_hybrid_mode_sends_short_caption_then_text_when_too_long(bot, monkeypatch):
    monkeypatch.setattr(main.config, "OUTPUT_MODE", "hybrid")
    long_mw = {**mw(), "definition": "a long definition " * 80}
    monkeypatch.setattr(main, "fetch_merriam_webster", lambda: long_mw)
    sent = []

    def fake_send_photo(chat_id, photo, caption):
        sent.append(("photo", chat_id, caption))
        return {"status": "ok", "detail": "", "migrate_to": None}

    def fake_send_message(chat_id, text):
        sent.append(("text", chat_id, text))
        return {"status": "ok", "detail": "", "migrate_to": None}

    monkeypatch.setattr(main, "send_photo", fake_send_photo)
    monkeypatch.setattr(main, "send_message", fake_send_message)
    main.main()

    expected = main.format_message(long_mw, ox())
    assert len(expected) > main.MAX_CAPTION_LEN
    assert sent == [
        ("photo", 42, main.format_caption(long_mw)),
        ("text", 42, expected),
    ]


def test_caption_stays_within_telegrams_limit():
    long_mw = {**mw(), "date": "Sunday, " + "December " * 300}
    caption = main.format_caption(long_mw)
    assert len(caption) <= 1024
    assert caption.count("<b>") == caption.count("</b>")
