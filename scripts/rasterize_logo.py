"""Rasterize crops of the ELLSA WOTD logo for the Pillow-drawn card.

The bot renders the card with Pillow, which cannot draw SVG, so the logo
crops are rendered once here and the PNGs are committed to assets/.

Dev-only helper: requires Playwright + Chromium (not a runtime dependency).
Run from the repo root:

    python scripts/rasterize_logo.py
"""
from pathlib import Path
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
LOGO_SVG = ROOT / "ELLSA WOTD Logo.svg"
ASSETS = ROOT / "assets"

# name -> (viewBox crop, output width, output height). Rendered at 2x the
# card's design size so the downscaled result stays crisp.
CROPS = {
    "monogram": ("432 107 411 581", 1040, 1470),
    "star": ("599 117 72 83", 288, 332),
}


def build_html(svg: str, view_box: str, width: int, height: int) -> str:
    svg = re.sub(r'viewBox="[^"]*"', f'viewBox="{view_box}"', svg, count=1)
    svg = re.sub(r"<svg\s", f'<svg width="{width}" height="{height}" ', svg, count=1)
    return (
        "<!doctype html><html><body style=\"margin:0;background:transparent\">"
        f"{svg}</body></html>"
    )


def main() -> None:
    svg = LOGO_SVG.read_text(encoding="utf-8")
    ASSETS.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, (view_box, width, height) in CROPS.items():
            page = browser.new_page(
                viewport={"width": width, "height": height}, device_scale_factor=1
            )
            page.set_content(build_html(svg, view_box, width, height))
            out = ASSETS / f"{name}.png"
            page.screenshot(path=str(out), omit_background=True)
            page.close()
            print(f"wrote {out.relative_to(ROOT)} ({width}x{height})")
        browser.close()


if __name__ == "__main__":
    main()
