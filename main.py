"""
ELLSA'S Word of the Day Bot
----------------------------
Runs once a day (triggered by GitHub Actions). Each run:
  1. Checks Telegram for any group/chat changes since the last run
     (bot added to a new group, bot removed from a group, or /start and
     /stop from a private chat) and updates the saved chat list.
  2. Fetches today's word from Merriam-Webster and from Oxford.
  3. Sends one combined message to every chat currently on the list,
     unless that day's word has already been sent.
  4. Saves the updated chat list back to chats.json (the GitHub Actions
     workflow commits this file back to the repo so it persists
     between runs).

No web server, no always-on process -- just a script that runs,
does its job, and exits.
"""

import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import config

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
API_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
CHATS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chats.json")

MW_FEED_URL = "https://www.merriam-webster.com/wotd/feed/rss2"
OXFORD_URL = "https://corp.oup.com/?lang=en_GB&siteid=oxfordlearnersdictionaries"

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; WordOfTheDayBot/1.0)"}

# Telegram rejects anything over 4096 characters; leave a little headroom.
MAX_MESSAGE_LEN = 4000

# Telegram caps a photo caption at 1024 characters.
MAX_CAPTION_LEN = 1024

# Iran stopped observing daylight saving time in 2022, but keep this a real
# timezone so the schedule stays correct if that ever changes again.
try:
    from zoneinfo import ZoneInfo

    TEHRAN_TZ = ZoneInfo("Asia/Tehran")
except Exception:  # e.g. Windows without the tzdata package
    TEHRAN_TZ = timezone(timedelta(hours=3, minutes=30))


def default_state():
    """A fresh state dict. A factory, not a constant, so that callers can
    never accidentally share (and mutate) the same list object."""
    return {"chat_ids": [], "last_update_id": 0, "last_sent_date": None}


SUBSCRIBE_TEXT = (
    "✅ You're subscribed to ELLSA's Word of the Day.\n"
    "Send /stop at any time to unsubscribe."
)
UNSUBSCRIBE_TEXT = "👋 You've been unsubscribed. Send /start to subscribe again."
NOT_SUBSCRIBED_TEXT = "You're not subscribed yet. Send /start to subscribe."


def _make_session():
    """A requests session that retries transient GET failures.

    Only GET is retried: retrying a POST /sendMessage could post the same
    message twice.
    """
    retry = Retry(
        total=3,
        backoff_factor=1.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
        raise_on_status=False,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update(HEADERS)
    return session


HTTP = _make_session()


def today_local():
    return datetime.now(TEHRAN_TZ).date()


# ---------- persistence ----------

def load_state():
    if not os.path.exists(CHATS_FILE):
        return default_state()
    try:
        with open(CHATS_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, ValueError) as e:
        raise RuntimeError(
            f"ERROR: could not read {CHATS_FILE} ({e}). Refusing to start from an "
            "empty chat list, because that would overwrite the saved subscribers. "
            "Fix or restore the file (check for leftover Git conflict markers)."
        ) from e
    if not isinstance(state, dict) or not isinstance(state.get("chat_ids", []), list):
        raise RuntimeError(
            f"ERROR: {CHATS_FILE} is not a valid state file. Refusing to start "
            "from an empty chat list; fix or restore the file."
        )
    state.setdefault("chat_ids", [])
    state.setdefault("last_update_id", 0)
    state.setdefault("last_sent_date", None)
    return state


def save_state(state):
    """Write the state atomically so a crash can't leave a truncated file."""
    tmp = CHATS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")
    os.replace(tmp, CHATS_FILE)


# ---------- keeping the chat list in sync ----------

def _command(text):
    """Return the bare command for a message like '/stop@MyBot foo'."""
    if not text or not text.startswith("/"):
        return ""
    return text.split()[0].split("@")[0].lower()


def sync_chats(state):
    """Pull any Telegram updates since the last run and update chat_ids:
    - bot added to a group -> add its chat_id
    - bot removed from a group -> drop its chat_id
    - /start from a private chat -> add that chat
    - /stop from a private chat -> drop that chat

    A direct message that is not a command is deliberately ignored: the
    bot lives in a public repo, so "anyone who DMs it gets subscribed"
    would let a stranger add themselves to the broadcast list.

    Never raises: a Telegram hiccup here must not stop the daily word.
    """
    try:
        resp = HTTP.get(
            f"{API_URL}/getUpdates",
            params={
                "offset": state["last_update_id"] + 1,
                "allowed_updates": json.dumps(["message", "my_chat_member"]),
                "timeout": 0,
            },
            timeout=15,
        )
        resp.raise_for_status()
        updates = resp.json().get("result", [])
    except (requests.RequestException, ValueError) as e:
        print(f"WARNING: could not fetch Telegram updates: {e}")
        return

    for update in updates:
        state["last_update_id"] = max(state["last_update_id"], update.get("update_id", 0))

        if "my_chat_member" in update:
            mcm = update["my_chat_member"]
            chat_id = mcm["chat"]["id"]
            status = mcm["new_chat_member"]["status"]
            if status in ("member", "administrator", "creator"):
                if chat_id not in state["chat_ids"]:
                    state["chat_ids"].append(chat_id)
                    print(f"Added chat {chat_id} (status: {status})")
            elif status in ("left", "kicked"):
                if chat_id in state["chat_ids"]:
                    state["chat_ids"].remove(chat_id)
                    print(f"Removed chat {chat_id} (status: {status})")

        message = update.get("message")
        if not message:
            continue

        chat = message.get("chat", {})
        chat_id = chat.get("id")
        if chat_id is None:
            continue

        # /start and /stop only make sense in a private chat. In a group,
        # one member must not be able to subscribe or unsubscribe everyone.
        if chat.get("type") != "private":
            continue

        command = _command(message.get("text"))
        if command == "/start":
            if chat_id not in state["chat_ids"]:
                state["chat_ids"].append(chat_id)
                print(f"Added chat {chat_id} (/start)")
            send_message(chat_id, SUBSCRIBE_TEXT)
        elif command == "/stop":
            if chat_id in state["chat_ids"]:
                state["chat_ids"].remove(chat_id)
                print(f"Removed chat {chat_id} (/stop)")
                send_message(chat_id, UNSUBSCRIBE_TEXT)
            else:
                send_message(chat_id, NOT_SUBSCRIBED_TEXT)


# ---------- Merriam-Webster ----------

def render_inline(tag):
    """Convert a BeautifulSoup tag's content to Telegram-HTML-safe text,
    turning MW's <em> emphasis into Telegram's <i> tag instead of flattening
    it to plain text. MW uses <em> both on the featured word itself
    (wherever it appears in an example) and on the publication/book title
    in a citation -- this preserves both."""
    parts = []
    for node in tag.children:
        if isinstance(node, str):
            parts.append(escape_html(str(node)))
        elif getattr(node, "name", None) == "em":
            parts.append(f"<i>{escape_html(node.get_text(' ', strip=True))}</i>")
        else:
            parts.append(escape_html(node.get_text(" ", strip=True)))
    text = "".join(parts)
    return re.sub(r"\s+", " ", text).strip()


def parse_merriam_webster(xml_bytes):
    """Parse MW's RSS feed. See fetch_merriam_webster for the feed shape."""
    root = ET.fromstring(xml_bytes)
    item = root.find("./channel/item")
    if item is None:
        raise ValueError("MW feed returned no items")

    word = item.findtext("title", "").strip()
    link = item.findtext("link", "").strip()
    ns = {"merriam": "https://www.merriam-webster.com/word-of-the-day"}
    definition = item.findtext("merriam:shortdef", default="", namespaces=ns).strip()

    date = None
    pub_date_raw = item.findtext("pubDate", "").strip()
    if pub_date_raw:
        try:
            dt = parsedate_to_datetime(pub_date_raw)
            date = f"{dt.strftime('%A')}, {dt.strftime('%B')} {dt.day}, {dt.year}"
        except Exception:
            date = None

    description_html = item.findtext("description", "") or ""
    soup = BeautifulSoup(description_html, "html.parser")

    # Pronunciation sits as plain text between the word's own <strong> tag
    # and the part-of-speech <em> tag, e.g.:
    #   <strong>prowess</strong> • \PROW-us\  • <em>noun</em><br/>
    # -- not every word necessarily has one, so this stays None if absent.
    pronunciation = None
    word_strong = soup.find("strong", string=lambda s: s and s.strip().lower() == word.lower())
    if word_strong:
        for sib in word_strong.next_siblings:
            name = getattr(sib, "name", None)
            if name in ("br", "p"):
                break
            if isinstance(sib, str):
                match = re.search(r"\\(.+?)\\", sib)
                if match:
                    pronunciation = match.group(1).strip()
                    break

    examples = []
    for p in soup.find_all("p"):
        if p.get_text(" ", strip=True).startswith("//"):
            examples.append(re.sub(r"^/+\s*", "", render_inline(p)))

    in_context = None
    label = soup.find("strong", string=re.compile(r"^\s*Examples:?\s*$"))
    if label and label.parent:
        quote_p = label.parent.find("p")
        if quote_p:
            in_context = render_inline(quote_p)

    return {
        "word": word,
        "pronunciation": pronunciation,
        "definition": definition,
        "link": link,
        "examples": examples,
        "in_context": in_context,
        "date": date,
    }


def fetch_merriam_webster():
    """Merriam-Webster's RSS feed description field, per item, holds:
      - MW's own one-or-more illustrative example sentences, each in a
        <p> starting with '//'
      - exactly one real "Examples:" section: a quoted excerpt from an
        actual publication, with a source attribution

    Note: the feed's HTML nests <p> tags inside <p> tags, which is invalid
    HTML -- Python's html.parser keeps that nesting literally rather than
    auto-closing it, so the "Examples:" quote is a *child* of its label's
    parent <p>, not a following sibling. (Verified against the live feed;
    see tests/fixtures/mw_feed.xml.)
    """
    resp = HTTP.get(MW_FEED_URL, timeout=15)
    resp.raise_for_status()
    return parse_merriam_webster(resp.content)


# ---------- Oxford ----------

OXFORD_SLIDE_SELECTOR = ".word-of-the-day-container .swiper-slide"
OXFORD_DATE_FORMAT = "%B %d, %Y"


def _parse_oxford_slide(slide):
    """Pull one word/definition/date out of a swiper slide, or None."""
    word_el = slide.select_one(".word")
    definition_el = slide.select_one(".definition")
    if word_el is None or definition_el is None:
        return None

    word = word_el.get_text(" ", strip=True)
    definition = re.sub(r"\s+", " ", definition_el.get_text(" ", strip=True)).strip()
    if not word or not definition:
        return None

    shown_date = None
    date_el = slide.select_one(".date")
    if date_el is not None:
        raw = date_el.get_text(" ", strip=True)
        try:
            shown_date = datetime.strptime(raw, OXFORD_DATE_FORMAT).date()
        except ValueError:
            print(f"WARNING: couldn't parse the Oxford date {raw!r}")

    return {"word": word, "definition": definition, "date": shown_date}


def parse_oxford(html, today=None):
    """Parse the word-of-the-day block embedded on OUP's corporate homepage.

    Raises if the block is missing or if it is not showing today's word --
    a stale page should be reported, not silently posted as today's word.
    """
    soup = BeautifulSoup(html, "html.parser")
    slides = soup.select(OXFORD_SLIDE_SELECTOR)
    if not slides:
        raise ValueError("Couldn't find Oxford's 'Word of the Day' block")

    entries = [entry for entry in map(_parse_oxford_slide, slides) if entry]
    if not entries:
        raise ValueError("Oxford's 'Word of the Day' block has no word/definition")

    expected = today or today_local()

    # If OUP ever turns this into a carousel of several days, prefer the
    # slide that is actually dated today rather than blindly taking the first.
    for entry in entries:
        if entry["date"] == expected:
            return {
                "word": entry["word"],
                "definition": entry["definition"],
                # A per-word OALD link would 404 for slang/neologisms, so
                # point at the page the word actually came from.
                "link": OXFORD_URL,
                "date": entry["date"].isoformat(),
            }

    newest = entries[0]
    if newest["date"] is not None:
        raise ValueError(
            f"Oxford's page is stale: it shows {newest['date'].isoformat()}, "
            f"expected {expected.isoformat()}"
        )
    raise ValueError("Oxford's 'Word of the Day' block has no usable date")


def fetch_oxford():
    """Oxford doesn't publish an official word-of-the-day feed or API (Lexico,
    which used to offer this, shut down in 2022). This instead reads the
    word-of-the-day box that Oxford University Press embeds on their own
    corporate homepage, which is plain HTML (no JavaScript rendering needed).

    This is the most fragile part of the bot: if OUP redesigns that page,
    this parser may need updating. It's written to degrade gracefully --
    if it fails, the bot still sends the Merriam-Webster word. See the
    README section "If the Oxford word stops showing up" for how to fix it.
    """
    resp = HTTP.get(OXFORD_URL, timeout=15)
    resp.raise_for_status()
    return parse_oxford(resp.text)


# ---------- messaging ----------

def escape_html(text):
    """Escape characters with special meaning in Telegram's HTML parse mode."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _mw_block(mw, include_examples=True, include_context=True):
    word_line = f"🇺🇸 <b>Merriam-Webster:</b> {escape_html(mw['word'])}"
    if mw.get("pronunciation"):
        word_line += f" <i>\\{escape_html(mw['pronunciation'])}\\</i>"
    block = f"\n{word_line}\n{escape_html(mw['definition'])}"

    if include_examples:
        for ex in mw.get("examples") or []:
            block += f"\n<i>e.g. {ex}</i>"

    # The "Examples:" section is real published usage, not MW's own
    # writing -- keep it visually separated with a blank line, and
    # keep its source attribution (already part of in_context).
    if include_context and mw.get("in_context"):
        word_label = escape_html(mw["word"].capitalize())
        block += f"\n\n<b>{word_label} in Context:</b> {mw['in_context']}"

    block += f'\n<a href="{escape_html(mw["link"])}">Full entry</a>'
    return block


def _truncate_html(text, limit):
    """Last-resort cut that never leaves a half-written tag behind."""
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    if cut.rfind("<") > cut.rfind(">"):
        cut = cut[: cut.rfind("<")]
    cut = cut.rstrip()
    for tag in ("a", "i", "b"):
        if cut.count(f"<{tag}") > cut.count(f"</{tag}>"):
            cut += f"</{tag}>"
    return cut + "…"


def format_message(mw, ox):
    header = "📖 <b>Word of the Day</b>"
    if mw and mw.get("date"):
        header += f" — {escape_html(mw['date'])}"
    footer = "\n@ELLSA_FUM\n@EllsaWordOfTheDayBot"

    # Telegram caps a message at 4096 characters. Rather than blindly cutting
    # the text (which can break the HTML), drop the optional flourishes first.
    include_examples = True
    include_context = True

    while True:
        parts = [header]
        if mw:
            parts.append(_mw_block(mw, include_examples, include_context))
        else:
            parts.append("\n🇺🇸 <b>Merriam-Webster:</b> <i>couldn't fetch today's word</i>")

        if ox:
            ox_block = (
                f"\n🇬🇧 <b>Oxford:</b> {escape_html(ox['word'])}\n"
                f"{escape_html(ox['definition'])}"
            )
            if ox.get("link"):
                ox_block += f'\n<a href="{escape_html(ox["link"])}">Source</a>'
            parts.append(ox_block)
        else:
            parts.append("\n🇬🇧 <b>Oxford:</b> <i>couldn't fetch today's word</i>")

        message = "\n".join(parts) + footer
        if len(message) <= MAX_MESSAGE_LEN:
            return message

        if include_examples and mw and mw.get("examples"):
            include_examples = False
            continue
        if include_context and mw and mw.get("in_context"):
            include_context = False
            continue
        return _truncate_html(message, MAX_MESSAGE_LEN)


def format_caption(mw):
    """Short caption for the card photo: Telegram caps captions at 1024."""
    header = "📖 <b>Word of the Day</b>"
    if mw and mw.get("date"):
        header += f" — {escape_html(mw['date'])}"
    return _truncate_html(
        f"{header}\n@ELLSA_FUM\n@EllsaWordOfTheDayBot", MAX_CAPTION_LEN
    )


# Telegram error descriptions that mean "this chat is gone for good".
_GONE_MARKERS = (
    "chat not found",
    "bot was blocked",
    "bot was kicked",
    "user is deactivated",
    "bot is not a member",
    "peer_id_invalid",
    "chat_write_forbidden",
)


def _classify_failure(status_code, description):
    """Map a Telegram error to 'gone' (prune it) or 'error' (keep it)."""
    d = description.lower()
    if "upgraded to a supergroup" in d:
        return "migrate"
    if any(marker in d for marker in _GONE_MARKERS):
        return "gone"
    return "error"


def _post_telegram(method, payload, files=None, timeout=15):
    """POST one Telegram method, retrying the transient failures.

    Returns {"status": "ok" | "gone" | "migrate" | "error",
             "detail": str, "migrate_to": int | None}
    """
    chat_id = payload.get("chat_id")

    for attempt in range(3):
        try:
            resp = requests.post(
                f"{API_URL}/{method}", data=payload, files=files, timeout=timeout
            )
        except requests.RequestException as e:
            print(f"Network error sending to {chat_id}: {e}")
            return {"status": "error", "detail": str(e), "migrate_to": None}

        if resp.ok:
            return {"status": "ok", "detail": "", "migrate_to": None}

        try:
            body = resp.json()
        except ValueError:
            body = {}
        description = body.get("description") or resp.text[:200]
        params = body.get("parameters") or {}

        if resp.status_code == 429:
            retry_after = min(int(params.get("retry_after", 3)), 30)
            print(f"Rate limited on {chat_id}; retrying in {retry_after}s")
            time.sleep(retry_after)
            continue

        if resp.status_code >= 500:
            time.sleep(2 * (attempt + 1))
            continue

        status = _classify_failure(resp.status_code, description)
        return {
            "status": status,
            "detail": description,
            "migrate_to": params.get("migrate_to_chat_id"),
        }

    return {"status": "error", "detail": "gave up after retries", "migrate_to": None}


def send_message(chat_id, text):
    """Send one text message."""
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "link_preview_options": json.dumps({"is_disabled": True}),
    }
    return _post_telegram("sendMessage", payload)


def send_photo(chat_id, photo_bytes, caption):
    """Send the Word of the Day card as a photo.

    The PNG stays in memory so a retry can resend the exact same upload.
    """
    payload = {
        "chat_id": chat_id,
        "caption": caption,
        "parse_mode": "HTML",
    }
    files = {"photo": ("word-of-the-day.png", photo_bytes, "image/png")}
    return _post_telegram("sendPhoto", payload, files=files, timeout=30)


# ---------- main ----------

def send_key(mw):
    """A stable id for "which word of the day is this".

    Prefer the date embedded in MW's entry link (.../ruthless-2026-11-20);
    fall back to today's date in Tehran when MW is unavailable.
    """
    if mw:
        match = re.search(r"(\d{4}-\d{2}-\d{2})$", mw.get("link") or "")
        if match:
            return match.group(1)
    return today_local().isoformat()


def main():
    if not TELEGRAM_TOKEN:
        print("ERROR: TELEGRAM_BOT_TOKEN environment variable is not set.")
        sys.exit(1)

    try:
        state = load_state()
    except RuntimeError as e:
        print(e)
        sys.exit(1)

    # Persist immediately: getUpdates confirms updates to Telegram, so if a
    # later step crashes, anything not written here is lost for good.
    sync_chats(state)
    save_state(state)

    try:
        mw = fetch_merriam_webster()
        print(f"Merriam-Webster word: {mw['word']}")
    except Exception as e:
        print(f"Merriam-Webster fetch failed: {e}")
        mw = None

    try:
        ox = fetch_oxford()
        print(f"Oxford word: {ox['word']}")
    except Exception as e:
        print(f"Oxford fetch failed: {e}")
        ox = None

    if not mw and not ox:
        print("Both sources failed -- nothing to send. Exiting without messaging chats.")
        sys.exit(1)

    key = send_key(mw)
    if state.get("last_sent_date") == key:
        print(f"Already sent the {key} word; skipping to avoid a duplicate post.")
        return

    date_label = None
    if not (mw and mw.get("date")):
        date_label = today_local().strftime("%B %d, %Y").replace(" 0", " ")

    mode = config.OUTPUT_MODE
    photo = caption = message = None
    send_followup_text = False

    if mode in ("image", "hybrid"):
        try:
            from card import render_card

            photo = render_card(mw, ox, date_label=date_label)
            print(f"Card rendered: {len(photo) // 1024} KB")
        except Exception as e:
            # The word must still go out if drawing fails for any reason.
            print(f"Card rendering failed ({e}); falling back to the text message.")
            mode = "text"

    if mode == "text":
        message = format_message(mw, ox)
    elif mode == "hybrid":
        message = format_message(mw, ox)
        if len(message) <= MAX_CAPTION_LEN:
            caption = message
        else:
            caption = format_caption(mw)
            send_followup_text = True
    else:
        caption = format_caption(mw)

    if message:
        print(f"Message length: {len(message)} characters")

    sent = 0
    failed = []
    for chat_id in list(state["chat_ids"]):
        if mode == "text":
            result = send_message(chat_id, message)
        else:
            result = send_photo(chat_id, photo, caption)
            if result["status"] == "ok" and send_followup_text:
                result = send_message(chat_id, message)
        status = result["status"]

        if status == "ok":
            sent += 1
            print(f"Sent to {chat_id}")
        elif status in ("gone", "migrate"):
            state["chat_ids"].remove(chat_id)
            print(f"Removed chat {chat_id}: {result['detail']}")
            new_id = result.get("migrate_to")
            if new_id and new_id not in state["chat_ids"]:
                state["chat_ids"].append(new_id)
                print(f"Chat {chat_id} was upgraded to a supergroup; now using {new_id}")
        else:
            failed.append(chat_id)
            print(f"Failed to send to {chat_id}: {result['detail']}")

    # Only mark the day as done if at least one chat actually got it, so a
    # totally failed run can still be retried by hand.
    if sent:
        state["last_sent_date"] = key

    save_state(state)
    print(f"Done: {sent} sent, {len(failed)} failed, {len(state['chat_ids'])} subscribed.")

    if failed:
        print(f"Chats kept for the next run: {failed}")
        sys.exit(1)


if __name__ == "__main__":
    main()
