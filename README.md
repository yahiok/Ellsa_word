# ELLSA'S Word of the Day Bot

A Telegram bot that posts the Merriam-Webster and Oxford words of the day
to any group it's added to. Runs once a day via GitHub Actions -- no
server, no hosting bill, no credit card.

## How it works

There's no bot process running 24/7. Instead, GitHub runs `main.py` on a
daily schedule. Each run:

1. Checks Telegram for changes since last time (bot added to or removed
   from a group, `/start` or `/stop` from a private chat) and updates the
   saved chat list.
2. Fetches today's words from Merriam-Webster and Oxford.
3. Sends one combined post to every chat on the list -- hybrid mode by
   default (image card plus full text), or the image-only or legacy text
   message -- unless that day's word was already sent, so a manual re-run
   can't double-post.
4. Commits the updated `chats.json` back to the repo (that's how it
   remembers between runs).

If one source is down, the message is still sent with the other. If both
are down, the run fails without messaging anyone.

## What gets sent

Each post is a 1080x1350 image card containing both words, their
pronunciations, definitions and the Merriam-Webster example. `card.py`
draws it with Pillow, using the ELLSA fonts and logo crops bundled in
`assets/`.

By default the bot runs in **hybrid** mode: it tries to use the full text
message as the card's caption. If that text fits within Telegram's
1024-character photo caption limit, the card is sent with the full text as
its caption; if it doesn't fit, the card is sent with the short caption
followed immediately by the full text message.

To send only the card with its short caption, set `OUTPUT_MODE = "image"`
in `config.py`. To send only the old text message, set
`OUTPUT_MODE = "text"` -- or set the `WOTD_OUTPUT_MODE` environment
variable, which the workflow exposes as an `output_mode` choice on manual
runs. If card rendering ever fails, the bot logs it and automatically
falls back to the text message, so a drawing bug can't stop the daily
word.

The card art is adaptive: definitions of any length are wrapped, and the
type is scaled down (then, as a last resort, ellipsized) until everything
fits between the header and the footer.

## Subscribing and unsubscribing

| Where | How |
| --- | --- |
| Group | Add `@EllsaWordOfTheDayBot` to the group. It starts posting automatically. |
| Group | Remove it from the group. It stops. |
| Private chat | Send `/start` to subscribe. |
| Private chat | Send `/stop` to unsubscribe. |

A direct message that isn't a command is ignored on purpose: the repo is
public, so "anyone who messages the bot gets subscribed" would let a
stranger add themselves to the broadcast list.

## About the posting time

The workflow runs at **09:53 Tehran time** (`.github/workflows/main.yml`).

That time will drift by a few minutes most days, and occasionally by much
more. This is not a bug in the bot -- GitHub's `schedule` trigger is
best-effort and explicitly not guaranteed. From GitHub's documentation:

> The `schedule` event can be delayed during periods of high loads of
> GitHub Actions workflow runs. High load times include the start of every
> hour. If the load is sufficiently high enough, some queued jobs may be
> dropped.

Two things follow from that:

- **Don't schedule on the hour.** `:00` is the busiest minute. The bot
  deliberately runs at `:53`.
- **Don't expect a clock.** If you ever need a minute-exact post, the
  scheduler has to move (an external cron service calling
  `workflow_dispatch`, or a host with real cron). Nothing else in the code
  needs to change.

Other things to know:

- Scheduled workflows only run on the default branch.
- In a public repo, scheduled workflows are disabled after 60 days with no
  repository activity. The bot's own daily commit usually counts as
  activity, but check the Actions tab if posts stop.
- The shortest allowed interval is 5 minutes.

## If the Oxford word stops showing up

Oxford has no official word-of-the-day feed or API, so `fetch_oxford()`
scrapes the "Word of the Day" box on Oxford University Press's corporate
homepage:

<https://corp.oup.com/?lang=en_GB&siteid=oxfordlearnersdictionaries>

It looks for `.word-of-the-day-container .swiper-slide`, then reads the
`.date`, `.word`, and `.definition` elements inside it. If OUP redesigns
that page, those selectors will need updating -- the failure shows up in
the run log as `Oxford fetch failed: ...`.

The parser also refuses a page whose date isn't today, so a stale page is
reported rather than posted as today's word.

To refresh the offline test fixtures after a site change:

```bash
python scripts/refresh_fixtures.py   # re-captures tests/fixtures/
pytest                               # confirm the parsers still match
```

Review the fixture diff before committing it.

## Running locally

```bash
pip install -r requirements.txt
pytest                              # offline parser tests
TELEGRAM_BOT_TOKEN=... python main.py
```

To preview the card without sending anything:

```bash
python scripts/preview_card.py          # short/long definitions, huge words, missing sources
python scripts/preview_card.py --real   # plus today's fetched words
```

Previews land in `mockups/card-previews/`. The logo crops in `assets/` are
generated once by `scripts/rasterize_logo.py` (dev-only; needs Playwright).

Be careful: `python main.py` sends a real message to every chat in
`chats.json`. To exercise the fetch/format path without sending anything:

```bash
python -c "import main; print(main.format_message(main.fetch_merriam_webster(), main.fetch_oxford()))"
```

## Privacy

`chats.json` is committed to this repository, and this repository is
public, so the Telegram chat IDs of every subscriber are visible in the
git history.

Chat IDs are not secrets in the way a token is, but they are still
personal identifiers, and publishing them was not something subscribers
agreed to. Options, in rough order of effort:

1. Make the repository private.
2. Keep the state outside git (a private Gist, or a small key-value store
   such as Cloudflare KV or Supabase) and stop committing `chats.json`.
3. Leave it, but add a note to the bot's `/start` reply saying the chat ID
   is stored publicly.

Note that making the repo private does not erase the IDs already in the
git history.
