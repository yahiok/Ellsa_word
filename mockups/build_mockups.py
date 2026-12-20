"""Render design mockups for the word-of-the-day card.

This is a design-preview script only -- it is not wired into the bot.
Run from the repo root:  python mockups/build_mockups.py
"""
from pathlib import Path
from string import Template
import random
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

DATA = {
    "date": "December 19, 2026",
    "footer_left": "@ELLSA_FUM",
    "footer_right": "@EllsaWordOfTheDayBot",
    "mw": {
        "code": "US",
        "source": "Merriam-Webster",
        "word": "serendipity",
        "pron": "\u02ccser-\u0259n-\u02c8di-p\u0259-t\u0113",
        "definition": "Finding valuable things not sought for.",
        "example": "e.g. \u201cA fortunate stroke of serendipity.\u201d",
    },
    "ox": {
        "code": "UK",
        "source": "Oxford",
        "word": "ephemeral",
        "pron": "\u026a\u02c8fem(\u0259)r\u0259l",
        "definition": "Lasting for a very short time.",
        "example": None,
    },
}

# --------------------------------------------------------------------------
# 1. Editorial / literary
# --------------------------------------------------------------------------

EDITORIAL = Template("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><style>
$fonts
body { font-family: 'Inter', sans-serif; background: #F3ECDD; }

.card {
  position: relative; width: 1080px; height: 1350px; overflow: hidden;
  background:
    radial-gradient(circle at 18% 8%, rgba(255,255,255,.55), transparent 42%),
    radial-gradient(circle at 86% 94%, rgba(166,126,66,.14), transparent 52%),
    #F3ECDD;
  color: #1B2633;
}
.grain {
  position: absolute; inset: 0; opacity: .07; pointer-events: none;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='320' height='320'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}
.frame-outer { position: absolute; inset: 40px; border: 1px solid rgba(163,124,63,.78); }
.frame-inner { position: absolute; inset: 50px; border: 1px solid rgba(163,124,63,.26); }

.content {
  position: relative; z-index: 2; height: 100%;
  padding: 104px 112px 82px; display: flex; flex-direction: column;
}

header { text-align: center; }
.eyebrow {
  font-size: 21px; font-weight: 650; letter-spacing: .44em;
  text-transform: uppercase; color: #9C7738; padding-left: .44em;
}
.date-row {
  margin-top: 17px; display: flex; align-items: center; justify-content: center; gap: 20px;
  font-size: 21px; font-weight: 500; letter-spacing: .07em; color: #4E5966;
}
.date-row .ln { width: 64px; height: 1px; background: rgba(156,119,56,.45); }

main { flex: 1; display: flex; flex-direction: column; justify-content: center; padding-top: 6px; }

.source {
  display: flex; align-items: center; gap: 14px;
  font-size: 18px; font-weight: 650; letter-spacing: .24em; text-transform: uppercase; color: #8A6A34;
}
.badge {
  border: 1px solid rgba(156,119,56,.6); border-radius: 999px;
  padding: 5px 13px 4px; font-size: 14px; font-weight: 750; letter-spacing: .14em; color: #7C5E2B;
}
.word {
  font-family: 'Cormorant', serif; font-weight: 550; font-size: 160px;
  line-height: 1.08; letter-spacing: -.022em; color: #15202D; margin-top: 4px;
}
.pron {
  font-size: 25px; font-weight: 450; letter-spacing: .025em; color: #8E6D37; margin-top: 10px;
}
.definition {
  font-size: 29px; font-weight: 430; line-height: 1.42; color: #2B3541;
  margin-top: 16px; max-width: 800px;
}
.example {
  font-family: 'Cormorant', serif; font-style: italic; font-weight: 500;
  font-size: 32px; color: #5E6873; margin-top: 12px;
}

.divider { display: flex; align-items: center; gap: 18px; margin: 44px 0 42px; }
.divider .ln { flex: 1; height: 1px; background: rgba(156,119,56,.42); }
.divider .gem { width: 9px; height: 9px; background: #A17D42; transform: rotate(45deg); }
.divider .dot { width: 4px; height: 4px; border-radius: 50%; background: rgba(156,119,56,.65); }

footer {
  border-top: 1px solid rgba(156,119,56,.34); padding-top: 24px;
  display: flex; align-items: center; justify-content: center; gap: 20px;
  font-size: 19px; font-weight: 550; letter-spacing: .09em; color: #6E6658;
}
footer .sep { width: 5px; height: 5px; border-radius: 50%; background: #A17D42; }
</style></head>
<body>
<div class="card">
  <div class="grain"></div>
  <div class="frame-outer"></div>
  <div class="frame-inner"></div>
  <div class="content">
    <header>
      <div class="eyebrow">Word of the Day</div>
      <div class="date-row"><span class="ln"></span>$date<span class="ln"></span></div>
    </header>
    <main>
      <section class="entry">
        <div class="source"><span class="badge">$mw_code</span>$mw_source</div>
        <div class="word">$mw_word</div>
        <div class="pron">/$mw_pron/</div>
        <p class="definition">$mw_definition</p>
        <p class="example">$mw_example</p>
      </section>
      <div class="divider"><span class="ln"></span><span class="dot"></span><span class="gem"></span><span class="dot"></span><span class="ln"></span></div>
      <section class="entry">
        <div class="source"><span class="badge">$ox_code</span>$ox_source</div>
        <div class="word">$ox_word</div>
        <div class="pron">/$ox_pron/</div>
        <p class="definition">$ox_definition</p>
      </section>
    </main>
    <footer><span>$footer_left</span><span class="sep"></span><span>$footer_right</span></footer>
  </div>
</div>
</body></html>
""")

# --------------------------------------------------------------------------
# 2. Minimal modern
# --------------------------------------------------------------------------

MINIMAL = Template("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><style>
$fonts
body { font-family: 'Inter', sans-serif; background: #F4F2EC; }

.card { position: relative; width: 1080px; height: 1350px; overflow: hidden; background: #F4F2EC; color: #131B17; display: flex; flex-direction: column; }

header {
  height: 252px; background: #0E5B45; color: #F7F4EA; padding: 64px 84px;
  display: flex; align-items: flex-start; justify-content: space-between; position: relative; overflow: hidden;
}
header::after {
  content: ""; position: absolute; width: 360px; height: 360px; border-radius: 50%;
  border: 1px solid rgba(247,244,234,.18); right: -90px; top: -150px;
}
header::before {
  content: ""; position: absolute; width: 120px; height: 120px; border-radius: 50%;
  background: rgba(247,244,234,.08); right: 86px; top: 138px;
}
.eyebrow { font-size: 22px; font-weight: 750; letter-spacing: .3em; text-transform: uppercase; }
.eyebrow-line { width: 54px; height: 4px; background: #D9B36A; margin-top: 22px; }
.header-right { text-align: right; position: relative; z-index: 2; }
.header-date { font-size: 22px; font-weight: 500; letter-spacing: .03em; color: #E9E4D6; }
.header-tag { margin-top: 10px; font-size: 13px; font-weight: 650; letter-spacing: .24em; text-transform: uppercase; color: rgba(247,244,234,.62); }

main { flex: 1; padding: 54px 84px 26px; display: flex; flex-direction: column; justify-content: center; gap: 46px; }
.entry { display: grid; grid-template-columns: 94px 1fr; gap: 8px 24px; align-items: start; }
.index { grid-column: 1; font-size: 23px; font-weight: 800; letter-spacing: .02em; color: #0E5B45; padding-top: 7px; }
.body { grid-column: 2; }
.source { display: flex; align-items: center; gap: 11px; font-size: 16px; font-weight: 750; letter-spacing: .18em; text-transform: uppercase; color: #68716B; }
.badge { background: #0E5B45; color: #F7F4EA; padding: 5px 10px 4px; border-radius: 4px; font-size: 14px; font-weight: 800; letter-spacing: .1em; }
.word { font-size: 118px; font-weight: 800; letter-spacing: -.052em; line-height: 1.06; color: #121A16; margin-top: 6px; }
.pron { font-size: 25px; font-weight: 500; letter-spacing: .015em; color: #0E5B45; margin-top: 14px; }
.definition { font-size: 30px; font-weight: 450; line-height: 1.36; color: #2B332E; margin-top: 14px; max-width: 740px; }
.example { font-size: 24px; font-style: italic; font-weight: 430; color: #6D766F; margin-top: 12px; }

.rule { height: 1px; background: #D8D5CB; margin-left: 118px; }

footer {
  margin: 0 84px 50px; padding-top: 26px; border-top: 1px solid #D8D5CB;
  display: flex; align-items: center; justify-content: space-between;
  font-size: 19px; font-weight: 650; letter-spacing: .035em; color: #3F4842;
}
footer .handles { display: flex; align-items: center; gap: 18px; }
footer .sep { width: 16px; height: 2px; background: #0E5B45; }
footer .square { width: 14px; height: 14px; background: #D9B36A; }
</style></head>
<body>
<div class="card">
  <header>
    <div class="header-left">
      <div class="eyebrow">Word of the Day</div>
      <div class="eyebrow-line"></div>
    </div>
    <div class="header-right">
      <div class="header-date">$date</div>
      <div class="header-tag">English &middot; Daily</div>
    </div>
  </header>
  <main>
    <section class="entry">
      <div class="index">01</div>
      <div class="body">
        <div class="source"><span class="badge">$mw_code</span>$mw_source</div>
        <div class="word">$mw_word</div>
        <div class="pron">/$mw_pron/</div>
        <p class="definition">$mw_definition</p>
        <p class="example">$mw_example</p>
      </div>
    </section>
    <div class="rule"></div>
    <section class="entry">
      <div class="index">02</div>
      <div class="body">
        <div class="source"><span class="badge">$ox_code</span>$ox_source</div>
        <div class="word">$ox_word</div>
        <div class="pron">/$ox_pron/</div>
        <p class="definition">$ox_definition</p>
      </div>
    </section>
  </main>
  <footer>
    <div class="handles"><span>$footer_left</span><span class="sep"></span><span>$footer_right</span></div>
    <div class="square"></div>
  </footer>
</div>
</body></html>
""")


# --------------------------------------------------------------------------
# 3. Dark night-study
# --------------------------------------------------------------------------

def make_stars():
    rng = random.Random(11)
    spans = []
    for _ in range(80):
        x = rng.uniform(0, 1080)
        y = rng.uniform(0, 1350)
        size = rng.uniform(1.0, 2.6)
        opacity = rng.uniform(0.16, 0.62)
        amber = rng.random() < 0.24
        color = "#E8C07A" if amber else "#DCE6FF"
        spans.append(
            f'<span style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;'
            f'width:{size:.2f}px;height:{size:.2f}px;border-radius:50%;'
            f'background:{color};opacity:{opacity:.2f};"></span>'
        )
    return "".join(spans)


NIGHT = Template("""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><style>
$fonts
body { font-family: 'Inter', sans-serif; background: #0A111E; }

.card {
  position: relative; width: 1080px; height: 1350px; overflow: hidden;
  background:
    radial-gradient(1100px 680px at 50% -4%, rgba(224,178,92,.16), transparent 62%),
    radial-gradient(900px 620px at 88% 106%, rgba(68,108,178,.20), transparent 64%),
    linear-gradient(158deg, #0B1324 0%, #111D33 54%, #0A111E 100%);
  color: #F5EDDD;
}
.stars { position: absolute; inset: 0; pointer-events: none; }
.frame-outer { position: absolute; inset: 40px; border: 1px solid rgba(224,178,92,.36); }
.frame-inner { position: absolute; inset: 50px; border: 1px solid rgba(224,178,92,.12); }

.content {
  position: relative; z-index: 2; height: 100%;
  padding: 102px 112px 80px; display: flex; flex-direction: column; align-items: center; text-align: center;
}

header { width: 100%; }
.eyebrow { font-size: 21px; font-weight: 600; letter-spacing: .46em; text-transform: uppercase; color: #E0B25C; padding-left: .46em; }
.date-row { margin-top: 18px; display: flex; align-items: center; justify-content: center; gap: 18px; font-size: 21px; font-weight: 450; letter-spacing: .07em; color: #A8B1C3; }
.date-row .ln { width: 54px; height: 1px; background: rgba(224,178,92,.4); }

main { flex: 1; width: 100%; display: flex; flex-direction: column; justify-content: center; align-items: center; padding-top: 4px; }

.source { display: flex; align-items: center; justify-content: center; gap: 15px; font-size: 17px; font-weight: 650; letter-spacing: .28em; text-transform: uppercase; color: #E0B25C; }
.source .ln { width: 50px; height: 1px; background: rgba(224,178,92,.45); }
.badge { border: 1px solid rgba(224,178,92,.55); border-radius: 999px; padding: 4px 11px 3px; font-size: 13px; font-weight: 750; letter-spacing: .16em; color: #ECC680; }
.word {
  font-family: 'Cormorant', serif; font-weight: 550; font-size: 166px; line-height: 1.08;
  letter-spacing: -.012em; color: #F5EDDD; margin-top: 2px;
  text-shadow: 0 0 46px rgba(224,178,92,.24), 0 2px 0 rgba(0,0,0,.28);
}
.pron { font-size: 24px; font-weight: 450; letter-spacing: .03em; color: #E0B25C; margin-top: 8px; }
.definition { font-size: 28px; font-weight: 400; line-height: 1.44; color: #D8DBD6; margin-top: 16px; max-width: 780px; }
.example { font-family: 'Cormorant', serif; font-style: italic; font-weight: 500; font-size: 33px; color: #B9C1CE; margin-top: 12px; }

.divider { display: flex; align-items: center; justify-content: center; gap: 20px; margin: 40px 0 38px; width: 100%; }
.divider .ln { flex: 1; max-width: 150px; height: 1px; }
.divider .ln.l { background: linear-gradient(to right, transparent, rgba(224,178,92,.55)); }
.divider .ln.r { background: linear-gradient(to left, transparent, rgba(224,178,92,.55)); }

footer {
  width: 100%; border-top: 1px solid rgba(224,178,92,.24); padding-top: 24px;
  display: flex; align-items: center; justify-content: center; gap: 20px;
  font-size: 19px; font-weight: 500; letter-spacing: .09em; color: #9DA7B9;
}
footer .sep { width: 5px; height: 5px; border-radius: 50%; background: #E0B25C; }
</style></head>
<body>
<div class="card">
  <div class="stars">$stars</div>
  <div class="frame-outer"></div>
  <div class="frame-inner"></div>
  <div class="content">
    <header>
      <div class="eyebrow">Word of the Day</div>
      <div class="date-row"><span class="ln"></span>$date<span class="ln"></span></div>
    </header>
    <main>
      <section class="entry">
        <div class="source"><span class="ln"></span><span class="badge">$mw_code</span>$mw_source<span class="ln"></span></div>
        <div class="word">$mw_word</div>
        <div class="pron">/$mw_pron/</div>
        <p class="definition">$mw_definition</p>
        <p class="example">$mw_example</p>
      </section>
      <div class="divider">
        <span class="ln l"></span>
        <svg width="16" height="16" viewBox="0 0 16 16"><path d="M8 0 L9.6 6.4 L16 8 L9.6 9.6 L8 16 L6.4 9.6 L0 8 L6.4 6.4 Z" fill="#E0B25C"/></svg>
        <span class="ln r"></span>
      </div>
      <section class="entry">
        <div class="source"><span class="ln"></span><span class="badge">$ox_code</span>$ox_source<span class="ln"></span></div>
        <div class="word">$ox_word</div>
        <div class="pron">/$ox_pron/</div>
        <p class="definition">$ox_definition</p>
      </section>
    </main>
    <footer><span>$footer_left</span><span class="sep"></span><span>$footer_right</span></footer>
  </div>
</div>
</body></html>
""")


def tokens():
    return {
        "fonts": FONTS_CSS,
        "date": DATA["date"],
        "footer_left": DATA["footer_left"],
        "footer_right": DATA["footer_right"],
        "mw_code": DATA["mw"]["code"],
        "mw_source": DATA["mw"]["source"],
        "mw_word": DATA["mw"]["word"],
        "mw_pron": DATA["mw"]["pron"],
        "mw_definition": DATA["mw"]["definition"],
        "mw_example": DATA["mw"]["example"] or "",
        "ox_code": DATA["ox"]["code"],
        "ox_source": DATA["ox"]["source"],
        "ox_word": DATA["ox"]["word"],
        "ox_pron": DATA["ox"]["pron"],
        "ox_definition": DATA["ox"]["definition"],
    }


def build():
    pages = {
        "01-editorial-literary": EDITORIAL.substitute(tokens()),
        "02-minimal-modern": MINIMAL.substitute(tokens()),
        "03-dark-night-study": NIGHT.substitute(tokens(), stars=make_stars()),
    }
    for name, html in pages.items():
        (HERE / f"{name}.html").write_text(html, encoding="utf-8")
        print("wrote", HERE / f"{name}.html")

    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1350}, device_scale_factor=1)
        for name in pages:
            page.goto((HERE / f"{name}.html").as_uri())
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(150)
            out = HERE / f"{name}.png"
            page.screenshot(path=str(out))
            print("rendered", out)
        browser.close()


if __name__ == "__main__":
    build()
