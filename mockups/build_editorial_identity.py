"""Editorial identity mockups built around the ELLSA WOTD logo.

Design preview only -- not wired into the bot.
Run from repo root:  python mockups/build_editorial_identity.py
"""
from pathlib import Path
from string import Template
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent

FONTS_CSS = """
@font-face { font-family: 'Cormorant'; src: url('fonts/cormorant.ttf'); font-weight: 300 700; font-style: normal; }
@font-face { font-family: 'Cormorant'; src: url('fonts/cormorant-italic.ttf'); font-weight: 300 700; font-style: italic; }
@font-face { font-family: 'Inter'; src: url('fonts/inter.ttf'); font-weight: 100 900; font-style: normal; }
@font-face { font-family: 'Inter'; src: url('fonts/inter-italic.ttf'); font-weight: 100 900; font-style: italic; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1080px; height: 1350px; overflow: hidden; }
"""

STAR_PATH = (
    "M635.106 117.323 C636.277 138.558 649.018 156.961 670.253 158.328 "
    "C649.018 159.695 636.277 178.098 635.106 199.333 "
    "C633.934 178.098 621.193 159.695 599.959 158.328 "
    "C621.193 156.961 633.934 138.558 635.106 117.323 Z"
)

CARD = Template("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><style>
$fonts
body { font-family: 'Inter', sans-serif; background: #F8F5FB; }

.card {
  position: relative; width: 1080px; height: 1350px; overflow: hidden;
  background:
    radial-gradient(860px 640px at 50% 4%, rgba(255,255,255,.85), transparent 68%),
    radial-gradient(760px 620px at 88% 100%, rgba(120,79,162,.075), transparent 64%),
    #F8F5FB;
  color: #2B1C3E;
}

.watermark {
  position: absolute; z-index: 0; pointer-events: none; user-select: none;
  $watermark_css
}

.frame-outer { position: absolute; inset: 36px; border: 1px solid rgba(120,79,162,.55); z-index: 1; }
.frame-inner { position: absolute; inset: 46px; border: 1px solid rgba(120,79,162,.16); z-index: 1; }

.content {
  position: relative; z-index: 2; height: 100%;
  padding: 88px 112px 74px; display: flex; flex-direction: column;
}

header { text-align: center; }
.brand-star { width: 22px; height: 26px; color: #784FA2; display: block; margin: 0 auto 4px; }
h1 {
  font-family: 'Cormorant', serif; font-weight: 600; font-size: 48px;
  line-height: 1.08; letter-spacing: .012em; color: #2B1C3E;
}
.dateline {
  margin-top: 10px; display: flex; align-items: center; justify-content: center; gap: 18px;
  font-size: 18px; font-weight: 500; letter-spacing: .075em; color: #6A5686;
}
.dateline .ln { width: 56px; height: 1px; background: rgba(120,79,162,.36); }

main { flex: 1; display: flex; flex-direction: column; justify-content: center; }

.source {
  display: flex; align-items: center; gap: 12px;
  font-size: 15px; font-weight: 650; letter-spacing: .21em; text-transform: uppercase; color: #6A4490;
}
.badge {
  display: inline-flex; align-items: center; justify-content: center;
  border: 1px solid rgba(120,79,162,.55); border-radius: 3px;
  background: rgba(120,79,162,.055);
  padding: 4px 8px 3px; font-size: 12px; font-weight: 750; letter-spacing: .15em; color: #5A3580;
}
.word {
  font-family: 'Cormorant', serif; font-weight: 590; font-size: 114px;
  line-height: 1.08; letter-spacing: -.012em; color: #2B1C3E; margin-top: 10px;
}
.pron {
  font-size: 22px; font-weight: 480; letter-spacing: .022em; color: #784FA2; margin-top: 10px;
}
.definition {
  font-size: 27px; font-weight: 430; line-height: 1.44; color: #3A2E4B;
  margin-top: 12px; max-width: 760px;
}
.example {
  font-family: 'Cormorant', serif; font-style: italic; font-weight: 500;
  font-size: 30px; color: #6E5C86; margin-top: 8px;
}

.divider { display: flex; align-items: center; gap: 18px; margin: 33px 0 31px; }
.divider .ln { flex: 1; height: 1px; max-width: 360px; }
.divider .ln.l { background: linear-gradient(to right, transparent, rgba(120,79,162,.34)); margin-left: auto; }
.divider .ln.r { background: linear-gradient(to left, transparent, rgba(120,79,162,.34)); margin-right: auto; }
.divider svg { width: 13px; height: 15px; color: #784FA2; flex: none; }

footer {
  border-top: 1px solid rgba(120,79,162,.28); padding-top: 20px;
  display: flex; align-items: center; justify-content: center; gap: 15px;
  font-size: 17px; font-weight: 550; letter-spacing: .065em; color: #5E4B79;
}
footer svg { width: 8px; height: 9px; color: #784FA2; opacity: .85; }
</style></head>
<body>
<div class="card">
  $watermark_html
  <div class="frame-outer"></div>
  <div class="frame-inner"></div>
  <div class="content">
    <header>
      <svg class="brand-star" viewBox="599 117 72 83" aria-hidden="true"><path d="$star_path" fill="currentColor"/></svg>
      <h1>Word of the Day</h1>
      <div class="dateline"><span class="ln"></span>$date<span class="ln"></span></div>
    </header>
    <main>
      <section class="entry">
        <div class="source"><span class="badge">US</span>Merriam-Webster</div>
        <div class="word">$mw_word</div>
        <div class="pron">/$mw_pron/</div>
        <p class="definition">$mw_definition</p>
        <p class="example">$mw_example</p>
      </section>
      <div class="divider">
        <span class="ln l"></span>
        <svg viewBox="599 117 72 83" aria-hidden="true"><path d="$star_path" fill="currentColor"/></svg>
        <span class="ln r"></span>
      </div>
      <section class="entry">
        <div class="source"><span class="badge">UK</span>Oxford</div>
        <div class="word">$ox_word</div>
        <div class="pron">/$ox_pron/</div>
        <p class="definition">$ox_definition</p>
      </section>
    </main>
    <footer>
      <span>@ELLSA_FUM</span>
      <svg viewBox="599 117 72 83" aria-hidden="true"><path d="$star_path" fill="currentColor"/></svg>
      <span>@EllsaWordOfTheDayBot</span>
    </footer>
  </div>
</div>
</body></html>
""")

DATA = {
    "date": "December 19, 2026",
    "mw": {
        "word": "serendipity",
        "pron": "\u02ccser-\u0259n-\u02c8di-p\u0259-t\u0113",
        "definition": "Finding valuable things not sought for.",
        "example": "e.g. \u201cA fortunate stroke of serendipity.\u201d",
    },
    "ox": {
        "word": "ephemeral",
        "pron": "\u026a\u02c8fem(\u0259)r\u0259l",
        "definition": "Lasting for a very short time.",
    },
}

VARIANTS = {
    # Primary: full logo centred as a quiet paper watermark
    "04-editorial-identity": {
        "watermark_html": '<img class="watermark" src="assets/logo.svg" alt="">',
        "watermark_css": (
            "left: 50%; top: 50%; width: 620px; transform: translate(-50%, -50%); "
            "opacity: .075;"
        ),
    },
    # Alternate: monogram watermark bleeding off the right edge
    "05-editorial-identity-alt": {
        "watermark_html": '<img class="watermark" src="assets/monogram.svg" alt="">',
        "watermark_css": (
            "right: -118px; top: 422px; width: 520px; "
            "opacity: .085;"
        ),
    },
}


def render():
    from playwright.sync_api import sync_playwright

    pages = {}
    for name, variant in VARIANTS.items():
        html = CARD.substitute(
            fonts=FONTS_CSS,
            star_path=STAR_PATH,
            date=DATA["date"],
            mw_word=DATA["mw"]["word"],
            mw_pron=DATA["mw"]["pron"],
            mw_definition=DATA["mw"]["definition"],
            mw_example=DATA["mw"]["example"],
            ox_word=DATA["ox"]["word"],
            ox_pron=DATA["ox"]["pron"],
            ox_definition=DATA["ox"]["definition"],
            watermark_html=variant["watermark_html"],
            watermark_css=variant["watermark_css"],
        )
        pages[name] = html
        (HERE / f"{name}.html").write_text(html, encoding="utf-8")
        print("wrote", name + ".html")

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
        for name in pages:
            page.goto((HERE / f"{name}.html").as_uri())
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(150)
            page.screenshot(path=str(HERE / f"{name}.png"))
            print("rendered", name + ".png")
        browser.close()


if __name__ == "__main__":
    render()
