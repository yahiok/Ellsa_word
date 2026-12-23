"""Bot configuration.

OUTPUT_MODE picks what the bot sends:

  "hybrid" -- the designed Word of the Day card, with the full text in its
              caption when it fits; otherwise the short caption followed by
              the full text message
  "image"  -- the designed Word of the Day card (a Telegram photo) with the
              short caption
  "text"   -- the legacy HTML message, for when the card is unwanted

Override without editing this file by setting the WOTD_OUTPUT_MODE
environment variable (the GitHub Actions workflow exposes it as a manual
run option).
"""
import os

OUTPUT_MODES = ("hybrid", "image", "text")

OUTPUT_MODE = os.environ.get("WOTD_OUTPUT_MODE", "hybrid").strip().lower()
if OUTPUT_MODE not in OUTPUT_MODES:
    OUTPUT_MODE = "hybrid"
