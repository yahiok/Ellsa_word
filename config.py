"""Bot configuration.

OUTPUT_MODE picks what the bot sends:

  "image" -- the designed Word of the Day card (a Telegram photo)
  "text"  -- the legacy HTML message, for when the card is unwanted

Override without editing this file by setting the WOTD_OUTPUT_MODE
environment variable (the GitHub Actions workflow exposes it as a manual
run option).
"""
import os

OUTPUT_MODES = ("image", "text")

OUTPUT_MODE = os.environ.get("WOTD_OUTPUT_MODE", "image").strip().lower()
if OUTPUT_MODE not in OUTPUT_MODES:
    OUTPUT_MODE = "image"
