"""Re-capture the offline test fixtures from the live sources.

Run this only when a source changes shape and you have checked that the new
output is what you want:

    python scripts/refresh_fixtures.py

Then run the tests and review the diff in tests/fixtures/ before committing.
"""

import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main  # noqa: E402

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
MERRIAM_NS = "https://www.merriam-webster.com/word-of-the-day"


def refresh_merriam_webster():
    resp = requests.get(main.MW_FEED_URL, headers=main.HEADERS, timeout=20)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    item = root.find("./channel/item")
    if item is None:
        raise SystemExit("MW feed returned no items")

    title = item.findtext("title", "")
    link = item.findtext("link", "")
    pub_date = item.findtext("pubDate", "")
    shortdef = item.findtext("merriam:shortdef", namespaces={"merriam": MERRIAM_NS}) or ""
    description = item.findtext("description", "") or ""

    rss = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:merriam="{MERRIAM_NS}">
  <channel>
    <title>Merriam-Webster's Word of the Day</title>
    <link>https://www.merriam-webster.com/word-of-the-day</link>
    <description>Merriam-Webster's Word of the Day</description>
    <item>
      <title>{escape(title)}</title>
      <link>{escape(link)}</link>
      <pubDate>{escape(pub_date)}</pubDate>
      <description>{escape(description)}</description>
      <merriam:shortdef>{escape(shortdef)}</merriam:shortdef>
    </item>
  </channel>
</rss>
"""
    (FIXTURES / "mw_feed.xml").write_text(rss, encoding="utf-8", newline="\n")


def refresh_oxford():
    resp = requests.get(main.OXFORD_URL, headers=main.HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    container = soup.select_one(".word-of-the-day-container")
    if container is None:
        raise SystemExit("Couldn't find the Oxford word-of-the-day container")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>Oxford Word of the Day (fixture)</title></head>
<body>
<div id="block_fixture" class="word-of-the-day alignfull block single">
{container.prettify()}
</div>
</body>
</html>
"""
    (FIXTURES / "oxford.html").write_text(html, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    FIXTURES.mkdir(parents=True, exist_ok=True)
    refresh_merriam_webster()
    refresh_oxford()
    print(f"Refreshed fixtures in {FIXTURES.name}/")
