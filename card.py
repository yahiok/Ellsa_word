"""Render the ELLSA Word of the Day card as a PNG.

The card is drawn with Pillow so the daily GitHub Actions run needs no
browser. Layout coordinates are written in the 1080x1350 design space
(the approved mockup) and rendered at 2x, then downsampled -- that keeps
text and hairlines crisp.

The design is deliberately adaptive: real dictionary definitions vary a
lot in length, so the entries are measured first and the type is scaled
down (and, as a last resort, the definitions ellipsized) until everything
fits between the header and the footer.

Everything visual lives in assets/: the ELLSA fonts and the logo crops
rasterized by scripts/rasterize_logo.py.
"""
from __future__ import annotations

import html
import io
import re
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
FONT_DIR = ASSETS / "fonts"

# Design space (the approved 4:5 mockup) and the render multiplier.
WIDTH, HEIGHT = 1080, 1350
SCALE = 2

# The ELLSA WOTD identity: logo purple on soft lilac paper.
PURPLE = (120, 79, 162)  # #784FA2, the exact fill of the logo
PAPER = (248, 245, 251)  # #F8F5FB
INK = (43, 28, 62)  # #2B1C3E
DEF_INK = (58, 46, 75)  # #3A2E4B
SOFT_INK = (106, 86, 134)  # #6A5686
QUOTE_INK = (110, 92, 134)  # #6E5C86
FOOTER_INK = (94, 75, 121)  # #5E4B79
SOURCE_INK = (106, 68, 144)  # #6A4490
BADGE_INK = (90, 53, 128)  # #5A3580

PAD_X = 112
PAD_TOP = 88
PAD_BOTTOM = 74
CONTENT_W = WIDTH - 2 * PAD_X
DEF_MAX_W = 760

# Main-entry type at full size, from the approved mockup.
BASE_WORD = 114
BASE_PRON = 22
BASE_DEF = 27
BASE_EXAMPLE = 30
MIN_SCALE = 0.55

DIVIDER_H = 33 + 15 + 31
FRAME_OUTER = 36
FRAME_INNER = 46

FONT_FILES = {
    "cormorant": FONT_DIR / "cormorant.ttf",
    "cormorant-italic": FONT_DIR / "cormorant-italic.ttf",
    "inter": FONT_DIR / "inter.ttf",
    "inter-italic": FONT_DIR / "inter-italic.ttf",
}

_TAG_RE = re.compile(r"<[^>]+>")


def u(value):
    """Design units -> device pixels."""
    return int(round(value * SCALE))


def _plain(text):
    """Dictionary snippets may carry light HTML; the card wants plain text."""
    text = _TAG_RE.sub("", text or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _blend(color, alpha, background=PAPER):
    """Flatten a translucent color onto the paper (Pillow draws RGB only)."""
    return tuple(round(f * alpha + b * (1 - alpha)) for f, b in zip(color, background))


# ---------- fonts ----------

_FONT_CACHE = {}


def _font(family, size, weight):
    """A variable-font instance, cached. `size` is in device pixels."""
    key = (family, int(size), int(weight))
    if key not in _FONT_CACHE:
        font = ImageFont.truetype(str(FONT_FILES[family]), int(size))
        try:
            if family.startswith("inter"):
                # Inter has an optical-size axis as well as weight.
                optical = min(32, max(14, size / SCALE))
                font.set_variation_by_axes([optical, weight])
            else:
                font.set_variation_by_axes([weight])
        except Exception:
            pass  # a static font would simply ignore the variation
        _FONT_CACHE[key] = font
    return _FONT_CACHE[key]


def _text_width(draw, text, font, tracking=0):
    """Width in design units, including optional letter-spacing."""
    if not text:
        return 0.0
    if tracking:
        width = sum(draw.textlength(ch, font=font) for ch in text)
        return (width + tracking * SCALE * (len(text) - 1)) / SCALE
    return draw.textlength(text, font=font) / SCALE


def _draw_tracked(draw, x, y, text, font, fill, tracking):
    """Draw with letter-spacing; x/y are device pixels."""
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill, anchor="la")
        x += draw.textlength(ch, font=font) + tracking


def _draw_line(draw, x, y, text, font, fill, line_h, tracking=0):
    """Draw one line vertically centered inside its CSS-like line box."""
    ascent, descent = font.getmetrics()
    offset = (line_h - (ascent + descent) / SCALE) / 2
    if tracking:
        _draw_tracked(draw, u(x), u(y + offset), text, font, fill, tracking * SCALE)
    else:
        draw.text((u(x), u(y + offset)), text, font=font, fill=fill, anchor="la")


# ---------- text fitting ----------

def _fit_size(draw, text, family, weight, max_size, min_size, max_width, tracking=0):
    """Largest design size (2px steps) at which `text` fits `max_width`."""
    size = max_size
    while size > min_size:
        font = _font(family, u(size), weight)
        if _text_width(draw, text, font, tracking) <= max_width:
            return size
        size -= 2
    return min_size


def _wrap(draw, text, font, max_width):
    """Greedy word wrap in design units; breaks words that are too long."""
    words = text.split()
    lines = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if not current or draw.textlength(trial, font=font) / SCALE <= max_width:
            current = trial
            continue
        lines.append(current)
        current = word
    if current:
        lines.append(current)

    # A single token wider than the line (a long URL, a chemical name...)
    # still has to fit: hard-break it by characters.
    broken = []
    for line in lines:
        while draw.textlength(line, font=font) / SCALE > max_width and len(line) > 1:
            cut = len(line)
            while cut > 1 and draw.textlength(line[:cut], font=font) / SCALE > max_width:
                cut -= 1
            broken.append(line[:cut])
            line = line[cut:]
        broken.append(line)
    return broken


def _ellipsize(draw, lines, max_lines, font, max_width):
    """Keep at most `max_lines`, folding the rest into a trailing ellipsis."""
    if len(lines) <= max_lines:
        return lines
    kept = lines[:max_lines]
    tail = " ".join(lines[max_lines:])
    candidate = f"{kept[-1]} {tail}".strip()
    while candidate and draw.textlength(candidate + "…", font=font) / SCALE > max_width:
        candidate = candidate[:-1].rstrip()
    kept[-1] = (candidate + "…") if candidate else "…"
    return kept


# ---------- background, watermark, frames ----------

def _radial(img, center, radii, color, max_alpha):
    """Soft elliptical glow, approximating the mockup's CSS gradients."""
    w, h = u(radii[0]), u(radii[1])
    mask = Image.radial_gradient("L").resize((w, h), Image.BILINEAR)
    mask = ImageOps.invert(mask)
    mask = mask.point(lambda v: int((v / 255) ** 1.6 * max_alpha * 255))
    layer = Image.new("RGB", (w, h), color)
    img.paste(layer, (u(center[0]) - w // 2, u(center[1]) - h // 2), mask)


def _background():
    img = Image.new("RGB", (u(WIDTH), u(HEIGHT)), PAPER)
    _radial(img, (540, 54), (860, 640), (255, 255, 255), 0.85)
    _radial(img, (950, 1350), (760, 620), PURPLE, 0.075)
    return img


def _paste(img, asset, x, y, width, opacity=1.0):
    """Paste a logo crop at a design-space position and width."""
    art = Image.open(ASSETS / asset).convert("RGBA")
    height = round(art.height * width / art.width)
    art = art.resize((u(width), u(height)), Image.LANCZOS)
    if opacity < 1:
        alpha = art.getchannel("A").point(lambda a: int(a * opacity))
        art.putalpha(alpha)
    img.paste(art, (u(x), u(y)), art)


def _draw_frames(draw):
    outer = _blend(PURPLE, 0.62)
    inner = _blend(PURPLE, 0.16)
    draw.rectangle(
        [u(FRAME_OUTER), u(FRAME_OUTER), u(WIDTH - FRAME_OUTER) - 1, u(HEIGHT - FRAME_OUTER) - 1],
        outline=outer,
        width=SCALE,
    )
    draw.rectangle(
        [u(FRAME_INNER), u(FRAME_INNER), u(WIDTH - FRAME_INNER) - 1, u(HEIGHT - FRAME_INNER) - 1],
        outline=inner,
        width=SCALE,
    )


# ---------- entry layout ----------

def _section_layout(draw, badge, label, entry, scale):
    """Measure one dictionary entry at a given type scale.

    Returns a dict with every size/line needed both for measuring and for
    drawing, so the two can never disagree.
    """
    section = {
        "badge": badge,
        "label": label,
        "scale": scale,
        "source_h": 24,
        "word": None,
        "pron": None,
        "definition": None,
        "example": None,
        "placeholder": None,
    }
    height = section["source_h"]

    if entry is None:
        size = BASE_EXAMPLE * scale
        font = _font("cormorant-italic", u(size), 500)
        lines = _wrap(draw, "Couldn't fetch today's word.", font, CONTENT_W)
        line_h = size * 1.2
        section["placeholder"] = {
            "lines": lines, "size": size, "line_h": line_h, "font": font
        }
        section["height"] = height + 12 + len(lines) * line_h
        return section

    word = _plain(entry.get("word"))
    if word:
        size = _fit_size(
            draw, word, "cormorant", 590,
            BASE_WORD * scale, min(BASE_WORD * scale, 40), CONTENT_W,
        )
        font = _font("cormorant", u(size), 590)
        line_h = size * 1.08
        section["word"] = {"text": word, "size": size, "line_h": line_h, "font": font}
        height += 10 + line_h

    pron = _plain(entry.get("pronunciation") or entry.get("pron"))
    pron = pron.strip("\\/ ")
    if pron:
        text = f"/{pron}/"
        size = _fit_size(
            draw, text, "inter", 480,
            BASE_PRON * scale, min(BASE_PRON * scale, 13), CONTENT_W, tracking=0.022,
        )
        font = _font("inter", u(size), 480)
        line_h = size * 1.2
        section["pron"] = {
            "text": text, "size": size, "line_h": line_h, "font": font, "tracking": 0.022
        }
        height += 10 + line_h

    definition = _plain(entry.get("definition"))
    if definition:
        size = BASE_DEF * scale
        font = _font("inter", u(size), 430)
        lines = _wrap(draw, definition, font, DEF_MAX_W)
        line_h = size * 1.44
        section["definition"] = {
            "lines": lines, "size": size, "line_h": line_h, "font": font,
            "max_width": DEF_MAX_W,
        }
        height += 12 + len(lines) * line_h

    examples = entry.get("examples") or []
    example = _plain(examples[0]) if examples else ""
    if example:
        text = example if example.lower().startswith("e.g.") else f"e.g. {example}"
        size = BASE_EXAMPLE * scale
        font = _font("cormorant-italic", u(size), 500)
        lines = _ellipsize(draw, _wrap(draw, text, font, DEF_MAX_W), 3, font, DEF_MAX_W)
        line_h = size * 1.2
        section["example"] = {
            "lines": lines, "size": size, "line_h": line_h, "font": font,
            "max_width": DEF_MAX_W,
        }
        height += 8 + len(lines) * line_h

    section["height"] = height
    return section


def _main_layout(draw, mw, ox, scale):
    sections = [
        _section_layout(draw, "US", "Merriam-Webster", mw, scale),
        _section_layout(draw, "UK", "Oxford", ox, scale),
    ]
    return sections, sum(s["height"] for s in sections) + DIVIDER_H


def _section_height(section):
    height = section["source_h"]
    if section["placeholder"]:
        height += 12 + len(section["placeholder"]["lines"]) * section["placeholder"]["line_h"]
    if section["word"]:
        height += 10 + section["word"]["line_h"]
    if section["pron"]:
        height += 10 + section["pron"]["line_h"]
    if section["definition"]:
        height += 12 + len(section["definition"]["lines"]) * section["definition"]["line_h"]
    if section["example"]:
        height += 8 + len(section["example"]["lines"]) * section["example"]["line_h"]
    section["height"] = height
    return height


def _trim_to_fit(draw, sections, available):
    """Last resort at minimum scale: fold long definitions/examples."""
    total = sum(s["height"] for s in sections) + DIVIDER_H
    guard = 0
    while total > available and guard < 200:
        guard += 1
        changed = False

        defs = [
            s for s in sections
            if s["definition"] and len(s["definition"]["lines"]) > 1
        ]
        if defs:
            section = max(defs, key=lambda s: len(s["definition"]["lines"]))
            block = section["definition"]
            block["lines"] = _ellipsize(
                draw, block["lines"], len(block["lines"]) - 1,
                block["font"], block["max_width"],
            )
            changed = True
        else:
            examples = [
                s for s in sections
                if s["example"] and len(s["example"]["lines"]) > 1
            ]
            if examples:
                section = max(examples, key=lambda s: len(s["example"]["lines"]))
                block = section["example"]
                block["lines"] = _ellipsize(
                    draw, block["lines"], len(block["lines"]) - 1,
                    block["font"], block["max_width"],
                )
                changed = True

        if not changed:
            break
        total = sum(_section_height(s) for s in sections) + DIVIDER_H
    return total


# ---------- header / footer ----------

HEADER_STAR = 26
HEADER_STAR_GAP = 4
HEADER_H1_SIZE = 48
HEADER_H1_LINE = HEADER_H1_SIZE * 1.08
HEADER_DATE_SIZE = 18
HEADER_DATE_LINE = HEADER_DATE_SIZE * 1.2
HEADER_DATE_GAP = 10
HEADER_H = HEADER_STAR + HEADER_STAR_GAP + HEADER_H1_LINE + HEADER_DATE_GAP + HEADER_DATE_LINE

FOOTER_SIZE = 17
FOOTER_LINE = FOOTER_SIZE * 1.2
FOOTER_PAD = 20
FOOTER_H = 1 + FOOTER_PAD + FOOTER_LINE


def _date_label(mw, date_label):
    if date_label:
        return date_label
    if mw and mw.get("date"):
        # MW's feed says "Friday, November 20, 2026"; the card is tighter.
        return re.sub(r"^[A-Za-z]+,\s*", "", mw["date"])
    return datetime.now().strftime("%B %d, %Y").replace(" 0", " ")


def _compose(draw, mw, ox, date_label):
    header_top = PAD_TOP
    footer_top = HEIGHT - PAD_BOTTOM - FOOTER_H
    available = footer_top - (header_top + HEADER_H)

    lo, hi = MIN_SCALE, 1.0
    best = MIN_SCALE
    sections, total = _main_layout(draw, mw, ox, MIN_SCALE)
    if total <= available:
        for _ in range(12):
            mid = (lo + hi) / 2
            trial_sections, trial_total = _main_layout(draw, mw, ox, mid)
            if trial_total <= available:
                best = mid
                lo = mid
            else:
                hi = mid
        sections, total = _main_layout(draw, mw, ox, best)
    else:
        _trim_to_fit(draw, sections, available)
        total = sum(s["height"] for s in sections) + DIVIDER_H

    main_top = header_top + HEADER_H + max(0, (available - total) / 2)
    return {
        "date": _date_label(mw, date_label),
        "header_top": header_top,
        "footer_top": footer_top,
        "main_top": main_top,
        "scale": best,
        "sections": sections,
        "main_height": total,
        "available": available,
    }


# ---------- drawing ----------

def _draw_header(draw, img, layout):
    top = layout["header_top"]
    _paste(img, "star.png", WIDTH / 2 - 11, top, 22)

    y = top + HEADER_STAR + HEADER_STAR_GAP
    h1_font = _font("cormorant", u(HEADER_H1_SIZE), 600)
    h1 = "Word of the Day"
    _draw_line(
        draw, WIDTH / 2 - _text_width(draw, h1, h1_font) / 2, y,
        h1, h1_font, INK, HEADER_H1_LINE,
    )

    y += HEADER_H1_LINE + HEADER_DATE_GAP
    date_font = _font("inter", u(HEADER_DATE_SIZE), 500)
    tracking = 0.075
    date_w = _text_width(draw, layout["date"], date_font, tracking)
    line_w, gap = 56, 18
    total = line_w * 2 + gap * 2 + date_w
    x = WIDTH / 2 - total / 2
    line_y = y + HEADER_DATE_LINE / 2
    draw.line([u(x), u(line_y), u(x + line_w), u(line_y)], fill=_blend(PURPLE, 0.36), width=SCALE)
    _draw_line(
        draw, x + line_w + gap, y, layout["date"], date_font, SOFT_INK,
        HEADER_DATE_LINE, tracking=tracking,
    )
    x += line_w + gap + date_w + gap
    draw.line([u(x), u(line_y), u(x + line_w), u(line_y)], fill=_blend(PURPLE, 0.36), width=SCALE)


def _draw_badge(draw, x, y, text, font):
    tracking = 0.15
    text_w = _text_width(draw, text, font, tracking)
    ascent, descent = font.getmetrics()
    text_h = (ascent + descent) / SCALE
    pad_x, pad_top, pad_bottom = 8, 4, 3
    box_w = text_w + pad_x * 2
    box_h = text_h + pad_top + pad_bottom
    draw.rounded_rectangle(
        [u(x), u(y), u(x + box_w), u(y + box_h)],
        radius=u(3),
        fill=_blend(PURPLE, 0.06),
        outline=_blend(PURPLE, 0.68),
        width=SCALE,
    )
    _draw_tracked(
        draw, u(x + pad_x), u(y + pad_top), text, font, BADGE_INK, tracking * SCALE
    )
    return box_w, box_h


def _draw_section(draw, section, y):
    x = PAD_X
    badge_font = _font("inter", u(12), 750)
    badge_w, badge_h = _draw_badge(
        draw, x, y + (section["source_h"] - 21) / 2, section["badge"], badge_font
    )

    label_font = _font("inter", u(15), 650)
    label_y = y + (section["source_h"] - 15 * 1.2) / 2
    _draw_line(
        draw, x + badge_w + 12, label_y, section["label"].upper(),
        label_font, SOURCE_INK, 15 * 1.2, tracking=0.21,
    )
    y += section["source_h"]

    if section["placeholder"]:
        block = section["placeholder"]
        y += 12
        for line in block["lines"]:
            _draw_line(draw, x, y, line, block["font"], QUOTE_INK, block["line_h"])
            y += block["line_h"]

    if section["word"]:
        block = section["word"]
        y += 10
        _draw_line(draw, x, y, block["text"], block["font"], INK, block["line_h"])
        y += block["line_h"]

    if section["pron"]:
        block = section["pron"]
        y += 10
        _draw_line(
            draw, x, y, block["text"], block["font"], PURPLE, block["line_h"],
            tracking=block["tracking"],
        )
        y += block["line_h"]

    if section["definition"]:
        block = section["definition"]
        y += 12
        for line in block["lines"]:
            _draw_line(draw, x, y, line, block["font"], DEF_INK, block["line_h"])
            y += block["line_h"]

    if section["example"]:
        block = section["example"]
        y += 8
        for line in block["lines"]:
            _draw_line(draw, x, y, line, block["font"], QUOTE_INK, block["line_h"])
            y += block["line_h"]

    return y


def _draw_divider(draw, img, y):
    center = WIDTH / 2
    line_y = y + 33 + 7.5
    max_len = 360
    gap = 18

    # Hairlines fade out towards the edges, like the mockup's gradient rules.
    for direction in (-1, 1):
        for i in range(max_len):
            t = 1 - i / (max_len - 1)  # solid at the star, transparent outside
            color = _blend(PURPLE, 0.34 * t)
            x = center + direction * (gap + i)
            draw.line([u(x), u(line_y), u(x) + SCALE, u(line_y)], fill=color, width=SCALE)

    _paste(img, "star.png", center - 6.5, y + 33, 13)


def _draw_footer(draw, img, layout):
    top = layout["footer_top"]
    draw.line(
        [u(PAD_X), u(top), u(WIDTH - PAD_X), u(top)],
        fill=_blend(PURPLE, 0.28), width=SCALE,
    )

    font = _font("inter", u(FOOTER_SIZE), 550)
    tracking = 0.065
    left, right = "@ELLSA_FUM", "@EllsaWordOfTheDayBot"
    star_w, star_h = 8, 9
    gap = 15
    row_y = top + 1 + FOOTER_PAD

    left_w = _text_width(draw, left, font, tracking)
    right_w = _text_width(draw, right, font, tracking)
    total = left_w + gap + star_w + gap + right_w
    x = WIDTH / 2 - total / 2

    _draw_line(draw, x, row_y, left, font, FOOTER_INK, FOOTER_LINE, tracking=tracking)
    _paste(
        img, "star.png",
        x + left_w + gap, row_y + (FOOTER_LINE - star_h) / 2, star_w,
        opacity=0.85,
    )
    _draw_line(
        draw, x + left_w + gap + star_w + gap, row_y, right, font, FOOTER_INK,
        FOOTER_LINE, tracking=tracking,
    )


# ---------- public API ----------

def render_card(mw, ox, date_label=None):
    """Render the card and return it as PNG bytes.

    `mw` and `ox` are the dicts from main.py's fetchers (or None when a
    source failed); `date_label` is an optional display date.
    """
    img = _background()
    _paste(img, "monogram.png", WIDTH + 118 - 520, 422, 520, opacity=0.085)

    draw = ImageDraw.Draw(img)
    _draw_frames(draw)
    layout = _compose(draw, mw, ox, date_label)

    _draw_header(draw, img, layout)
    y = layout["main_top"]
    _draw_section(draw, layout["sections"][0], y)
    y += layout["sections"][0]["height"]
    _draw_divider(draw, img, y)
    y += DIVIDER_H
    _draw_section(draw, layout["sections"][1], y)
    _draw_footer(draw, img, layout)

    img = img.resize((WIDTH, HEIGHT), Image.LANCZOS)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def render_card_to_file(path, mw, ox, date_label=None):
    """Render the card and write it to `path`; returns the path."""
    data = render_card(mw, ox, date_label)
    Path(path).write_bytes(data)
    return path


def layout_metrics(mw, ox, date_label=None):
    """Measure the card without rendering the artwork.

    Useful for tests and for checking that unusually long definitions
    still fit between the header and the footer.
    """
    draw = ImageDraw.Draw(Image.new("RGB", (u(WIDTH), u(HEIGHT)), PAPER))
    layout = _compose(draw, mw, ox, date_label)

    right = PAD_X
    lines = []
    truncated = False
    for section in layout["sections"]:
        for block_name in ("word", "pron", "definition", "example", "placeholder"):
            block = section[block_name]
            if not block:
                continue
            if "lines" in block:
                widths = [
                    _text_width(draw, line, block["font"], block.get("tracking", 0))
                    for line in block["lines"]
                ]
                lines.extend(block["lines"])
                truncated = truncated or any(line.endswith("…") for line in block["lines"])
            else:
                widths = [
                    _text_width(draw, block["text"], block["font"], block.get("tracking", 0))
                ]
            right = max(right, PAD_X + max(widths or [0]))

    bottom = layout["main_top"] + layout["main_height"]
    return {
        "scale": layout["scale"],
        "main_top": layout["main_top"],
        "main_bottom": bottom,
        "main_height": layout["main_height"],
        "available": layout["available"],
        "footer_top": layout["footer_top"],
        "fits": layout["main_height"] <= layout["available"] + 1e-6,
        "truncated": truncated,
        "definition_lines": [
            len(s["definition"]["lines"]) if s["definition"] else 0
            for s in layout["sections"]
        ],
        "max_text_right": right,
        "text": lines,
    }

