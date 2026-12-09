"""
designer.py (ARABIC) - renders the daily Arabic carousel (1080 x 1350 JPEGs) from the ENGLISH
readings JSON that writer.py produced.

The English readings are translated to Modern Standard Arabic with the same local Ollama model
writer.py uses. Every translation is cached in output/translations_ar.json, so each sentence is
translated only once (the carousel and the reel share the same cache).

Run:
    python designer.py 2026-11-30
    python designer.py 2026-11-30 --src ../english_project/output/readings_2026-11-30.json

Install:  python -m pip install pillow numpy arabic-reshaper python-bidi

Fonts (put the .ttf files in a folder named "fonts" next to this script):
    Harmattan   Arabic headings + body   https://fonts.google.com/specimen/Harmattan
    (Cairo / Tajawal / Amiri / Noto Naskh Arabic also work; Windows falls back to Segoe UI / Arial)
    NotoSansSymbols-Regular.ttf  (zodiac symbols; Windows "Segoe UI Symbol" is used automatically)

RULE USED EVERYWHERE IN THIS FILE: functions take LOGICAL (normal typed) Arabic text and shape it
exactly once, right before drawing. wrap() therefore returns logical lines.
"""
import copy
import glob
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import date

import arabic_reshaper
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    from bidi.algorithm import get_display
except ImportError:                                   # newer python-bidi
    from bidi import get_display

from astro import SIGNS, ELEMENT

W, H = 1080, 1350
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")

HANDLE = "@astroooreadings_arabic"
HANDLE_AR = ""        # optional Arabic display name for the footer, e.g. "توقعات الأبراج"; empty = show the @handle
HANDLE_TEXT = HANDLE_AR or HANDLE
TELEGRAM_LINE = ""

GOLD = (233, 207, 148)
BODY = (244, 240, 255)
MUTED = (178, 170, 214)
ACCENT = {"fire": (255, 140, 96), "earth": (132, 208, 142),
          "air": (130, 196, 255), "water": (196, 150, 255)}
TINT = {"fire": (190, 64, 44), "earth": (38, 120, 76),
        "air": (46, 104, 200), "water": (110, 56, 190)}

# ======================= Arabic vocabulary =======================
AR_SIGNS = {"Aries": "الحمل", "Taurus": "الثور", "Gemini": "الجوزاء", "Cancer": "السرطان",
            "Leo": "الأسد", "Virgo": "العذراء", "Libra": "الميزان", "Scorpio": "العقرب",
            "Sagittarius": "القوس", "Capricorn": "الجدي", "Aquarius": "الدلو", "Pisces": "الحوت"}
DATES = {"Aries": "Mar 21 - Apr 19", "Taurus": "Apr 20 - May 20", "Gemini": "May 21 - Jun 20",
         "Cancer": "Jun 21 - Jul 22", "Leo": "Jul 23 - Aug 22", "Virgo": "Aug 23 - Sep 22",
         "Libra": "Sep 23 - Oct 22", "Scorpio": "Oct 23 - Nov 21", "Sagittarius": "Nov 22 - Dec 21",
         "Capricorn": "Dec 22 - Jan 19", "Aquarius": "Jan 20 - Feb 18", "Pisces": "Feb 19 - Mar 20"}
AR_DATES = {"Aries": "21 مارس - 19 أبريل", "Taurus": "20 أبريل - 20 مايو", "Gemini": "21 مايو - 20 يونيو",
            "Cancer": "21 يونيو - 22 يوليو", "Leo": "23 يوليو - 22 أغسطس", "Virgo": "23 أغسطس - 22 سبتمبر",
            "Libra": "23 سبتمبر - 22 أكتوبر", "Scorpio": "23 أكتوبر - 21 نوفمبر",
            "Sagittarius": "22 نوفمبر - 21 ديسمبر", "Capricorn": "22 ديسمبر - 19 يناير",
            "Aquarius": "20 يناير - 18 فبراير", "Pisces": "19 فبراير - 20 مارس"}
AR_ELEMENTS = {"fire": "ناري", "earth": "ترابي", "air": "هوائي", "water": "مائي"}
AR_ELEMENTS_PL = {"fire": "النارية", "earth": "الترابية", "air": "الهوائية", "water": "المائية"}
AR_PLANETS = {"Sun": "الشمس", "Moon": "القمر", "Mercury": "عطارد", "Venus": "الزهرة", "Mars": "المريخ",
              "Jupiter": "المشتري", "Saturn": "زحل", "Uranus": "أورانوس", "Neptune": "نبتون", "Pluto": "بلوتو"}
_PHASES = {"new moon": "المحاق", "waxing crescent": "هلال متزايد", "first quarter": "التربيع الأول",
           "waxing gibbous": "أحدب متزايد", "full moon": "البدر", "waning gibbous": "أحدب متناقص",
           "last quarter": "التربيع الأخير", "third quarter": "التربيع الأخير",
           "waning crescent": "هلال متناقص"}
AR_MOON_PHASES = _PHASES
AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
             "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
AR_WEEKDAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]   # Monday = 0

GLYPH = {s: chr(0x2648 + i) for i, s in enumerate(SIGNS)}
PAIRS = [SIGNS[i:i + 2] for i in range(0, 12, 2)]


def moon_phase_ar(phase):
    return _PHASES.get(str(phase).strip().lower(), phase)


def weekday_ar(d0):          # independent of the computer's locale
    return AR_WEEKDAYS[d0.weekday()]


def month_ar(d0):
    return AR_MONTHS[d0.month - 1]


def planet_ar(name):
    return AR_PLANETS.get(name, name)


# ======================= Arabic text engine =======================
_AR_LETTERS = re.compile(r"[\u0600-\u06FF\u0750-\u077F]")
_SHAPED = re.compile(r"[\uFB50-\uFDFF\uFE70-\uFEFF]")
_reshaper = arabic_reshaper.ArabicReshaper({"delete_harakat": False, "support_ligatures": True})


def has_ar(text):
    t = str(text)
    return bool(_AR_LETTERS.search(t) or _SHAPED.search(t))


def ar(text):
    """Logical text -> display text (joined letters, right-to-left). Safe on Latin/digits and
    never shapes the same string twice."""
    text = "" if text is None else str(text)
    if not text or _SHAPED.search(text) or not _AR_LETTERS.search(text):
        return text
    return get_display(_reshaper.reshape(text), base_dir="R")


def text_w(font, text):
    return font.getlength(ar(text))


def dt(draw, xy, text, font, fill, anchor="ms"):
    """draw.text for logical text (shapes once)."""
    draw.text(xy, ar(text), font=font, fill=fill, anchor=anchor)


# ======================= fonts =======================
def _first(patterns, folders):
    for folder in folders:
        for pat in patterns:
            hits = sorted(h for h in glob.glob(os.path.join(folder, "**", pat), recursive=True)
                          if "italic" not in os.path.basename(h).lower()
                          and os.sep + "output" + os.sep not in h)
            if hits:
                return hits[0]
    return None


WIN = "C:/Windows/Fonts"
LIN = "/usr/share/fonts/truetype/dejavu"
SEARCH = [FONT_DIR, HERE]
_cache = {}
AR_SCALE = 1.2          # Harmattan is drawn small for its point size; this evens it out with Latin fonts


# BASIC layout on purpose: ar() already shapes + reorders the text. If Pillow used its Raqm engine
# (present in some builds, absent in others) it would shape/reverse a second time and flip the Arabic.
BASIC = getattr(getattr(ImageFont, "Layout", ImageFont), "BASIC", getattr(ImageFont, "LAYOUT_BASIC", 0))


def _sized(path, size, weight=None):
    scale = AR_SCALE if "harmattan" in os.path.basename(path).lower() else 1.0
    f = ImageFont.truetype(path, int(round(size * scale)), layout_engine=BASIC)
    if weight:
        try:
            axes = f.get_variation_axes()
            lo, hi = axes[0]["minimum"], axes[0]["maximum"]
            f.set_variation_by_axes([max(lo, min(hi, weight))])
        except Exception:
            pass                                    # static font: nothing to set
    return f


ARABIC_FONT_PATTERNS = ["Harmattan*.ttf", "Cairo*.ttf", "Tajawal*.ttf", "Amiri*.ttf",
                        "NotoNaskhArabic*.ttf", "NotoSansArabic*.ttf", "IBMPlexSansArabic*.ttf"]


def _need(path):
    if not path:
        raise SystemExit("No Arabic-capable font found. Put Harmattan-Regular.ttf and Harmattan-Bold.ttf "
                         "(or Cairo / Tajawal / Amiri) in the 'fonts' folder next to designer.py.")
    return path


def head(size):
    key = ("head", size)
    if key not in _cache:
        p = _first(["Harmattan-Bold.ttf", "Harmattan-SemiBold.ttf"], SEARCH) or \
            _first(ARABIC_FONT_PATTERNS, SEARCH) or \
            _first(["segoeuib.ttf", "arialbd.ttf", "tahomabd.ttf", "DejaVuSans-Bold.ttf"], [WIN, LIN])
        _cache[key] = _sized(_need(p), size, 700)
    return _cache[key]


def body(size, weight=500):
    key = ("body", size, weight)
    if key not in _cache:
        names = {400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold"}
        win = ["segoeuib.ttf", "arialbd.ttf", "tahomabd.ttf"] if weight >= 600 else ["segoeui.ttf", "arial.ttf", "tahoma.ttf"]
        p = _first([f"Harmattan-{names.get(weight, 'Medium')}.ttf"], SEARCH) or \
            _first(ARABIC_FONT_PATTERNS, SEARCH) or \
            _first(win + ["DejaVuSans.ttf"], [WIN, LIN])
        _cache[key] = _sized(_need(p), size, weight)
    return _cache[key]


def _glyph_ok(font):
    def sig(ch):
        im = Image.new("L", (160, 160)); ImageDraw.Draw(im).text((10, 10), ch, font=font, fill=255)
        return im.tobytes()
    return sig("\u2648") != sig("\U0010FFFF") and sig("\u2653") != sig("\U0010FFFF")


def glyph_font(size):
    key = ("glyph", size)
    if key not in _cache:
        for patterns, folders in ((["NotoSansSymbols*.ttf"], SEARCH), (["seguisym.ttf"], [WIN]),
                                  (["DejaVuSans.ttf"], [LIN])):
            p = _first(patterns, folders)
            if p and _glyph_ok(ImageFont.truetype(p, 40, layout_engine=BASIC)):
                _cache[key] = ImageFont.truetype(p, size, layout_engine=BASIC)
                break
        else:
            raise SystemExit("No font with zodiac symbols found. Put NotoSansSymbols-Regular.ttf in the fonts folder.")
    return _cache[key]


# ======================= drawing helpers =======================
def tracked(draw, x, y, text, font, fill, tracking=0, align="l"):
    """Text on a baseline (anchor x by left / middle / right). Latin text gets letter-spacing;
    Arabic is drawn as one joined string (spacing would break the letter joins)."""
    text = str(text)
    if has_ar(text):
        s = ar(text)
        draw.text((x, y), s, font=font, fill=fill, anchor={"m": "ms", "r": "rs"}.get(align, "ls"))
        return font.getlength(s)
    ws = [font.getlength(c) for c in text]
    total = sum(ws) + tracking * (len(text) - 1)
    x = x - (total / 2 if align == "m" else total if align == "r" else 0)
    for c, w_ in zip(text, ws):
        draw.text((x, y), c, font=font, fill=fill, anchor="ls")
        x += w_ + tracking
    return total


def longest_word(text, font):
    return max((text_w(font, w_) for w_ in str(text).split()), default=0)


def fit_text(draw, text, font_fn, max_w, start, minimum, step=2):
    """Largest font whose longest word fits max_w."""
    size = start
    while size > minimum and longest_word(text, font_fn(size)) > max_w:
        size -= step
    return font_fn(size)


def wrap(text, font, max_w):
    """Greedy word wrap measured on the SHAPED width. Returns LOGICAL lines (shape each when drawing)."""
    lines, cur = [], ""
    for w_ in str(text).split():
        test = (cur + " " + w_).strip()
        if text_w(font, test) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur); cur = w_
    return lines + ([cur] if cur else [])


def glow_text(img, xy, text, font, fill, glow, radius=14, anchor="ms"):
    s = ar(text)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, s, font=font, fill=glow + (190,), anchor=anchor)
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(radius)))
    ImageDraw.Draw(img).text(xy, s, font=font, fill=fill, anchor=anchor)


def sparkle(draw, cx, cy, r, fill):
    pts = []
    for i in range(8):
        ang = math.pi / 4 * i
        rad = r if i % 2 == 0 else r * 0.22
        pts.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
    draw.polygon(pts, fill=fill)


def overlay():
    return Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))     # drawn at 2x, downscaled = smooth edges


def merge(img, ov):
    img.alpha_composite(ov.resize((W, H), Image.LANCZOS))


def C2(v):
    return v * 2


# ======================= background =======================
def background(seed, n_slides, idx, tint_top, tint_bot, margins_only=False):
    rng = np.random.default_rng(seed)
    field = np.zeros((H, W), np.float32)
    amp, total = 1.0, 0.0
    for cols, rows in ((3, 4), (6, 8), (12, 16), (24, 32)):
        pano = rng.random((rows, cols * n_slides)).astype(np.float32)       # one panorama across all slides
        crop = pano[:, idx * cols:(idx + 1) * cols]
        im = Image.fromarray(np.ascontiguousarray(crop), mode="F").resize((W, H), Image.BICUBIC)
        field += np.asarray(im, np.float32) * amp
        total += amp; amp *= 0.5
    field /= total
    neb = np.clip((field - 0.40) * 2.7, 0, 1) ** 1.4
    t = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    base = np.array((7, 7, 24), np.float32) * (1 - t) + np.array((22, 12, 46), np.float32) * t
    tint = np.array(tint_top, np.float32) * (1 - t) + np.array(tint_bot, np.float32) * t
    img = base + neb[..., None] * tint * 1.15
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)                          # vignette
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    img *= (1 - 0.30 * np.clip(d, 0, 1.2) ** 2)[..., None]
    img += np.random.default_rng(seed + 99).normal(0, 1.0, (H, W, 1)).astype(np.float32)   # fine grain
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")

    srng = np.random.default_rng(seed * 31 + idx)                            # stars
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(layer)
    for _ in range(420):
        x, y = srng.integers(0, W), srng.integers(0, H)
        b = srng.random() ** 3
        a = int(60 + 195 * b)
        r = 1.6 if b > 0.5 else 1.0
        sd.ellipse((x - r, y - r, x + r, y + r), fill=(255, 250, 240, a))
    glow = layer.filter(ImageFilter.GaussianBlur(5))
    out.alpha_composite(glow); out.alpha_composite(layer)
    ov = overlay(); od = ImageDraw.Draw(ov)
    for _ in range(7):
        sx = srng.integers(40, W - 40)
        if margins_only:                                   # stay in the side margins, clear of the text
            sx = srng.integers(30, 150) if srng.random() < 0.5 else srng.integers(W - 150, W - 30)
        sparkle(od, sx * 2, srng.integers(40, H - 40) * 2,
                srng.integers(14, 30), (255, 244, 220, int(srng.integers(120, 220))))
    merge(out, ov)
    return out


# ======================= slide parts =======================
def footer(img, idx, n):
    d = ImageDraw.Draw(img)
    r, gap = 6, 26
    x0 = W / 2 - gap * (n - 1) / 2
    for i in range(n):
        cx = x0 + i * gap
        fill = GOLD if i == idx else (90, 84, 130)
        d.ellipse((cx - r, 1240 - r, cx + r, 1240 + r), fill=fill)
    tracked(d, W / 2, 1296, HANDLE_TEXT, body(26, 600), MUTED, tracking=1, align="m")
    if idx < n - 1:                                                           # swipe arrow
        ov = overlay(); od = ImageDraw.Draw(ov)
        x, y = (W - 70) * 2, 1290 * 2
        od.line((x - 36, y, x + 8, y), fill=GOLD + (230,), width=5)
        od.line((x - 8, y - 14, x + 8, y, ), fill=GOLD + (230,), width=5)
        od.line((x - 8, y + 14, x + 8, y), fill=GOLD + (230,), width=5)
        merge(img, ov)


def glass_card(img, box, accent):
    x0, y0, x1, y1 = box
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + 14, x1, y1 + 14), 36, fill=(0, 0, 0, 120))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
    region = img.crop(box).filter(ImageFilter.GaussianBlur(16))          # stars melt into soft light
    dark = Image.new("RGBA", region.size, (12, 8, 34, 168))
    region.alpha_composite(dark)
    mask = Image.new("L", (region.width * 2, region.height * 2), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), 72, fill=255)
    img.paste(region, (x0, y0), mask.resize(region.size, Image.LANCZOS))
    ov = overlay(); od = ImageDraw.Draw(ov)
    od.rounded_rectangle([v * 2 for v in box], 72, outline=accent + (130,), width=3)
    od.rounded_rectangle([(x0 + 2) * 2, (y0 + 2) * 2, (x1 - 2) * 2, (y1 - 2) * 2], 70,
                         outline=(255, 255, 255, 36), width=2)
    merge(img, ov)


def sign_glyph(img, cx, cy, sign, size=112):
    acc = ACCENT[ELEMENT[sign]]
    ov = overlay(); od = ImageDraw.Draw(ov)
    R = size // 2
    od.ellipse(((cx - R) * 2, (cy - R) * 2, (cx + R) * 2, (cy + R) * 2),
               fill=(255, 255, 255, 14), outline=acc + (230,), width=4)
    od.ellipse(((cx - R + 9) * 2, (cy - R + 9) * 2, (cx + R - 9) * 2, (cy + R - 9) * 2),
               outline=acc + (80,), width=2)
    merge(img, ov)
    glow_text(img, (cx, cy + 2), GLYPH[sign], glyph_font(int(size * 0.5)), acc, acc, radius=10, anchor="mm")


def pill(img, x, y, label, accent, right=False):
    """Small rounded label. x is the LEFT edge, or the RIGHT edge when right=True."""
    d = ImageDraw.Draw(img)
    f = body(19, 700)
    if has_ar(label):
        w_ = text_w(f, label) + 34
    else:
        w_ = sum(f.getlength(c) for c in label) + 3 * (len(label) - 1) + 30
    if right:
        x = x - w_
    ov = overlay(); od = ImageDraw.Draw(ov)
    od.rounded_rectangle((x * 2, (y - 26) * 2, (x + w_) * 2, (y + 12) * 2), 34,
                         fill=accent + (40,), outline=accent + (170,), width=2)
    merge(img, ov)
    tracked(d, x + w_ / 2, y - 1, label, f, accent, tracking=3, align="m")
    return w_


def sign_block(img, box, sign, r):
    """One sign card, mirrored for right-to-left reading."""
    x0, y0, x1, y1 = box
    acc = ACCENT[ELEMENT[sign]]
    glass_card(img, box, acc)
    d = ImageDraw.Draw(img)
    pad = 46
    gcx = x1 - pad - 56                                       # glyph sits on the RIGHT
    sign_glyph(img, gcx, y0 + 40 + 56, sign)
    tr = gcx - 56 - 28                                        # right edge of the name block
    name = AR_SIGNS[sign]
    nf = fit_text(d, name, head, tr - (x0 + pad + 190), 64, 36)
    dt(d, (tr, y0 + 40 + 62), name, nf, GOLD, "rs")
    dt(d, (tr, y0 + 40 + 100), AR_DATES[sign], body(21, 600), MUTED, "rs")
    pill(img, x0 + pad, y0 + 40 + 36, AR_ELEMENTS[ELEMENT[sign]], acc)          # element pill on the LEFT

    dy = y0 + 40 + 112 + 24                                   # divider
    d.line((x0 + pad, dy, x1 - pad, dy), fill=acc + (110,), width=2)
    inner_w = x1 - x0 - 2 * pad
    avail = y1 - 34 - (dy + 28)

    for rsize in range(31, 17, -1):                           # shrink until everything fits the card
        rf, sf = body(rsize, 500), body(max(18, rsize - 4), 500)
        lr, ls = int(rf.size * 1.5), int(sf.size * 1.5)
        rl = wrap(r["reading"], rf, inner_w)
        ll = wrap(r["love"], sf, inner_w - 120)
        tl = wrap(r["tip"], sf, inner_w - 120)
        need = len(rl) * lr + 22 + len(ll) * ls + 14 + len(tl) * ls + 8
        if need <= avail:
            break
    used = need - 8
    y = dy + 28 + max(0, min(34, (avail - used) // 2)) + int(rf.size * 0.95)
    for ln in rl:
        dt(d, (x1 - pad, y), ln, rf, BODY, "rs"); y += lr
    y += 22
    for label, lines in (("لنفسك", ll), ("نصيحة", tl)):
        pill(img, x1 - pad, y, label, acc, right=True)
        for i, ln in enumerate(lines):
            dt(d, (x1 - pad - 118, y + i * ls), ln, sf, BODY, "rs")
        y += len(lines) * ls + 14


# ======================= slides =======================
def slide_signs(day, idx, n, pair):
    seed = date.fromisoformat(day["date"]).toordinal()
    img = background(seed, n, idx, TINT[ELEMENT[pair[0]]], TINT[ELEMENT[pair[1]]])
    sign_block(img, (45, 48, W - 45, 598), pair[0], day["readings"][pair[0]])
    sign_block(img, (45, 628, W - 45, 1178), pair[1], day["readings"][pair[1]])
    footer(img, idx, n)
    return img


def wheel(img, cx, cy, facts):
    p = facts["placements"]
    sun_lon = SIGNS.index(p["Sun"]["sign"]) * 30 + p["Sun"]["degree"] + 0.5
    moon_lon = SIGNS.index(p["Moon"]["sign"]) * 30 + p["Moon"]["degree"] + 0.5
    Ro, Ri = 300, 212
    pos = lambda lon, r: (cx + r * math.cos(math.radians(180 + lon)), cy - r * math.sin(math.radians(180 + lon)))
    ov = overlay(); od = ImageDraw.Draw(ov)
    sun_i = SIGNS.index(p["Sun"]["sign"])
    acc = ACCENT[ELEMENT[SIGNS[sun_i]]]
    mid = (Ro + Ri) / 2
    od.arc((C2(cx - Ro), C2(cy - Ro), C2(cx + Ro), C2(cy + Ro)), -(210 + 30 * sun_i) % 360, -(180 + 30 * sun_i) % 360,
           fill=acc + (70,), width=C2(Ro - Ri))
    od.ellipse((C2(cx - Ro), C2(cy - Ro), C2(cx + Ro), C2(cy + Ro)), outline=GOLD + (230,), width=4)
    od.ellipse((C2(cx - Ri), C2(cy - Ri), C2(cx + Ri), C2(cy + Ri)), outline=GOLD + (160,), width=3)
    od.ellipse((C2(cx - Ro - 22), C2(cy - Ro - 22), C2(cx + Ro + 22), C2(cy + Ro + 22)), outline=GOLD + (60,), width=2)
    for i in range(12):
        a, b = pos(30 * i, Ri), pos(30 * i, Ro)
        od.line((C2(a[0]), C2(a[1]), C2(b[0]), C2(b[1])), fill=GOLD + (120,), width=2)
    for deg in range(0, 360, 5):                          # fine ticks on the outside of the outer ring
        a, b = pos(deg, Ro), pos(deg, Ro + (12 if deg % 10 == 0 else 7))
        od.line((C2(a[0]), C2(a[1]), C2(b[0]), C2(b[1])), fill=GOLD + (90,), width=2)
    merge(img, ov)
    for i, s in enumerate(SIGNS):                          # 12 glyphs
        gx, gy = pos(30 * i + 15, mid)
        col = ACCENT[ELEMENT[s]] if i == sun_i else (225, 218, 245)
        ImageDraw.Draw(img).text((gx, gy), GLYPH[s], font=glyph_font(44), fill=col, anchor="mm")
    ov = overlay(); od = ImageDraw.Draw(ov)                # sun + moon markers
    sx, sy = pos(sun_lon, Ro + 40)
    od.ellipse((C2(sx - 15), C2(sy - 15), C2(sx + 15), C2(sy + 15)), fill=GOLD + (255,), outline=(255, 245, 210, 255), width=3)
    od.ellipse((C2(sx - 24), C2(sy - 24), C2(sx + 24), C2(sy + 24)), outline=GOLD + (110,), width=2)
    mx, my = pos(moon_lon, Ro + 40)
    od.ellipse((C2(mx - 14), C2(my - 14), C2(mx + 14), C2(my + 14)), fill=(238, 240, 255, 255))
    od.ellipse((C2(mx - 4), C2(my - 18), C2(mx + 20), C2(my + 6)), fill=(0, 0, 0, 0))      # transparent bite = crescent
    merge(img, ov)


def next_sign(s):
    return SIGNS[(SIGNS.index(s) + 1) % 12]


def sky_notes(facts):
    """Up to two short Arabic notes for the cover / sky scene."""
    p = facts["placements"]
    notes = []
    if facts["retrograde"]:
        notes.append("تراجع: " + "، ".join(planet_ar(x) for x in facts["retrograde"][:4]))
    if facts["new_moon_today"]:
        notes.append("المحاق (قمر جديد) اليوم")
    if facts["full_moon_today"]:
        notes.append("البدر (قمر كامل) اليوم")
    if facts["moon_sign_changed"]:
        m = p["Moon"]                       # at midday: degree >= 15 means it has not changed yet
        notes.append(f"ينتقل القمر إلى برج {AR_SIGNS[next_sign(m['sign'])]} لاحقاً اليوم" if m["degree"] >= 15
                     else f"دخل القمر برج {AR_SIGNS[m['sign']]} في وقت سابق اليوم")
    return notes


def slide_cover(day, n):
    facts = day["facts"]; d0 = date.fromisoformat(day["date"]); seed = d0.toordinal()
    img = background(seed, n, 0, (96, 60, 190), (40, 70, 170), margins_only=True)
    d = ImageDraw.Draw(img)
    tracked(d, W / 2, 100, "توقعات الأبراج اليومية", body(30, 600), GOLD, align="m")
    tracked(d, W / 2, 158, weekday_ar(d0), body(28, 500), MUTED, align="m")
    glow_text(img, (W / 2, 330), str(d0.day), head(170), BODY, (150, 110, 255), radius=22)
    tracked(d, W / 2, 395, f"{month_ar(d0)} {d0.year}", head(40), GOLD, align="m")
    cx, cy = W / 2, 770
    wheel(img, cx, cy, facts)
    d = ImageDraw.Draw(img)
    p = facts["placements"]
    tracked(d, cx, cy - 56, "القمر في برج", body(23, 600), MUTED, align="m")
    moon_name = AR_SIGNS[p["Moon"]["sign"]]
    mf = fit_text(d, moon_name, head, 340, 70, 36)
    glow_text(img, (cx, cy + 22), moon_name, mf, BODY, (150, 110, 255), radius=14)
    dt(d, (cx, cy + 66), moon_phase_ar(facts["moon_phase"]), body(27, 500), GOLD, "mm")

    ly = 1108                                              # legend (mirrored: Sun on the right)
    ov = overlay(); od = ImageDraw.Draw(ov)
    od.ellipse((C2(W / 2 + 282), C2(ly - 9), C2(W / 2 + 300), C2(ly + 9)), fill=GOLD + (255,))
    od.ellipse((C2(W / 2 - 36), C2(ly - 9), C2(W / 2 - 18), C2(ly + 9)), fill=(238, 240, 255, 255))
    merge(img, ov)
    d = ImageDraw.Draw(img)
    dt(d, (W / 2 + 270, ly), f"الشمس في برج {AR_SIGNS[p['Sun']['sign']]}", body(26, 500), BODY, "rm")
    dt(d, (W / 2 - 48, ly), f"القمر في برج {AR_SIGNS[p['Moon']['sign']]}", body(26, 500), BODY, "rm")

    for i, t in enumerate(sky_notes(facts)[:2]):
        tracked(d, W / 2, 1170 + i * 40, t, body(23, 600), MUTED, align="m")
    tw = tracked(d, W / 2 - 34, 1272, "اسحب لتعرف برجك", body(27, 700), GOLD, align="m")
    ov = overlay(); od = ImageDraw.Draw(ov)
    x, y = (W / 2 - 34 + tw / 2 + 62) * 2, 1264 * 2
    od.line((x - 44, y, x + 6, y), fill=GOLD + (230,), width=5)
    od.line((x - 10, y - 14, x + 6, y), fill=GOLD + (230,), width=5)
    od.line((x - 10, y + 14, x + 6, y), fill=GOLD + (230,), width=5)
    merge(img, ov)
    return img


def slide_cta(day, idx, n):
    seed = date.fromisoformat(day["date"]).toordinal()
    img = background(seed, n, idx, (120, 70, 200), (190, 130, 60))
    d = ImageDraw.Draw(img)
    ov = overlay(); od = ImageDraw.Draw(ov)
    cx, cy = W // 2, 400
    for rr, a in ((150, 200), (190, 100), (230, 50)):
        od.ellipse((C2(cx - rr), C2(cy - rr), C2(cx + rr), C2(cy + rr)), outline=GOLD + (a,), width=3)
    merge(img, ov)
    glow_text(img, (cx, cy + 40), "؟", head(220), GOLD, (190, 130, 255), radius=24, anchor="mm")
    glow_text(img, (W / 2, 720), "ما هو", head(78), BODY, (150, 110, 255), radius=16)
    glow_text(img, (W / 2, 830), "برجك؟", head(112), GOLD, (150, 110, 255), radius=18)
    for i, ln in enumerate(("اكتبه في التعليقات", "لتحصل على قراءتك الشخصية")):
        dt(d, (W / 2, 905 + i * 56), ln, body(38, 500), BODY, "mm")
    labels = ["احفظ", "شارك", "تابع"]                         # first label ends up on the right
    f = body(28, 700)
    widths = [text_w(f, t) + 64 for t in labels]
    gap = 22
    xs, x = [], W / 2 + (sum(widths) + gap * 2) / 2
    for w_ in widths:                                         # lay out right-to-left
        xs.append(x - w_); x -= w_ + gap
    ov = overlay(); od = ImageDraw.Draw(ov)
    for xx, w_ in zip(xs, widths):
        od.rounded_rectangle((C2(xx), C2(1020), C2(xx + w_), C2(1080)), 60, fill=GOLD + (36,), outline=GOLD + (200,), width=3)
    merge(img, ov)
    d = ImageDraw.Draw(img)
    for t, xx, w_ in zip(labels, xs, widths):
        tracked(d, xx + w_ / 2, 1060, t, f, GOLD, align="m")
    if TELEGRAM_LINE:
        d.text((W / 2, 1140), ar(TELEGRAM_LINE), font=body(24, 500), fill=MUTED, anchor="mm")
    tracked(d, W / 2, 1196, "للترفيه فقط", body(21, 600), (140, 132, 180), align="m")
    footer(img, idx, n)
    return img


# ======================= English -> Arabic translation =======================
CACHE_PATH = os.path.join(HERE, "output", "translations_ar.json")
_tcache = None
_GLOSSARY = ", ".join(f"{k} = {v}" for k, v in AR_SIGNS.items())
_SCHEMA = {"type": "object", "properties": {"arabic": {"type": "string"}}, "required": ["arabic"]}
_HARAKAT = re.compile(r"[\u064B-\u065F\u0670]")
_EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2728]")


def _llm_settings():
    try:
        import writer as Wr                      # same model + server the English pipeline uses
        return Wr.OLLAMA_URL, Wr.MODEL
    except Exception:
        return (os.environ.get("OLLAMA_URL", "http://localhost:11434"),
                os.environ.get("OLLAMA_MODEL", "qwen2.5:7b"))


def ask_ollama(prompt, seed, temp, field="arabic", schema=None, num_predict=500):
    url, model = _llm_settings()
    body_ = json.dumps({"model": model, "prompt": prompt, "format": schema or _SCHEMA, "stream": False,
                        "options": {"temperature": temp, "seed": seed, "num_predict": num_predict}}).encode()
    req = urllib.request.Request(f"{url}/api/generate", data=body_, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(json.loads(r.read())["response"]).get(field, "")


def _load_cache():
    global _tcache
    if _tcache is None:
        _tcache = {}
        if os.path.exists(CACHE_PATH):
            with open(CACHE_PATH, encoding="utf-8-sig") as f:
                _tcache = json.load(f)
    return _tcache


def _save_cache():
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(_tcache, f, ensure_ascii=False, indent=1)


def _clean_ar(s):
    s = _HARAKAT.sub("", str(s)).replace("*", "").replace('"', "").replace("«", "").replace("»", "")
    return re.sub(r"\s+", " ", s).strip()


def _valid_ar(src, out):
    if not out or not _AR_LETTERS.search(out) or _EMOJI.search(out):
        return False
    if re.search(r"[A-Za-z]{3,}", out):                          # English left in the answer
        return False
    ratio = len(out) / max(1, len(src))
    return 0.3 <= ratio <= 2.0


def translate(text):
    """English -> Modern Standard Arabic with Ollama (cached). Text that is already Arabic is returned unchanged."""
    text = (text or "").strip()
    if not text or has_ar(text):
        return text
    cache = _load_cache()
    if text in cache:
        return cache[text]
    prompt = f"""Translate this daily horoscope text from English into Modern Standard Arabic.
Rules: warm, natural, concise, written like a native Arabic horoscope writer. Keep the same meaning, tone and
roughly the same length. Do not add or drop ideas. Use these zodiac names if they appear: {_GLOSSARY}.
No English words, no emojis, no diacritics, no explanations. Address the reader directly.
English: {text}
Return JSON {{"arabic": "..."}}."""
    out = ""
    try:
        for attempt in range(4):
            out = _clean_ar(ask_ollama(prompt, 1000 + attempt, 0.2 + 0.15 * attempt))
            if _valid_ar(text, out):
                break
            out = ""
    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as e:
        raise RuntimeError(f"Ollama is not reachable ({e.__class__.__name__}). Start Ollama and run again; "
                           f"finished translations are cached in output/translations_ar.json.")
    if not out:
        raise RuntimeError(f"Ollama did not return a clean Arabic translation for: {text[:80]}")
    cache[text] = out
    _save_cache()
    return out


def end_sentence(s):
    s = s.strip()
    return s if s[-1:] in ".!?؟" else s + "."


def arabic_day(day):
    """Copy of writer.py's JSON with reading / love / tip of all 12 signs translated to Arabic."""
    out = copy.deepcopy(day)
    for s in SIGNS:
        r = day["readings"][s]
        print(f"  translating {s} ...", flush=True)
        out["readings"][s] = {**r, "reading": translate(r["reading"]),
                              "love": translate(r["love"]), "tip": translate(r["tip"])}
    return out


# ======================= caption + driver =======================
def caption(day):
    d0 = date.fromisoformat(day["date"]); f = day["facts"]
    lines = [f"توقعات الأبراج ليوم {weekday_ar(d0)} {d0.day} {month_ar(d0)} \u2728",
             f"القمر في برج {AR_SIGNS[f['moon_sign']]} \u00b7 {moon_phase_ar(f['moon_phase'])}", "",
             "اسحب لتجد برجك، ثم اكتبه في التعليقات لقراءة شخصية \U0001F4AC",
             "احفظ المنشور وأرسله إلى صديق يحتاجه.", "",
             "للترفيه فقط.", "",
             "#توقعات_الأبراج #الأبراج #برجك_اليوم #حظك_اليوم #فلك #أبراج #علم_الفلك"]
    return "\n".join(lines)


def render_day(day, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    n = 1 + len(PAIRS) + 1
    slides = [("cover", slide_cover(day, n))]
    for i, pair in enumerate(PAIRS):
        slides.append((f"{pair[0].lower()}_{pair[1].lower()}", slide_signs(day, i + 1, n, pair)))
    slides.append(("cta", slide_cta(day, n - 1, n)))
    paths = []
    for i, (name, im) in enumerate(slides):
        p = os.path.join(out_dir, f"carousel_{i:02d}_{name}.jpg")
        im.convert("RGB").save(p, "JPEG", quality=93, subsampling=0, optimize=True)
        paths.append(p)
    with open(os.path.join(out_dir, "caption.txt"), "w", encoding="utf-8") as f:
        f.write(caption(day))
    return paths


def describe_fonts():
    def name(f):
        return os.path.basename(f.path)
    print("Fonts in use:")
    print("  headings :", name(head(40)))
    print("  body     :", name(body(30, 500)))
    print("  symbols  :", name(glyph_font(40)))
    if "harmattan" not in name(head(40)).lower():
        print("  (Harmattan not found: using a fallback Arabic font. Put Harmattan-*.ttf in the 'fonts' folder.)")


def load_day(d0, argv):
    src = argv[argv.index("--src") + 1] if "--src" in argv else os.path.join(HERE, "output", f"readings_{d0}.json")
    if not os.path.exists(src):
        sys.exit(f"Missing {src}\nCopy the English output/readings_{d0}.json here, or pass --src <path>.")
    with open(src, encoding="utf-8-sig") as f:
        return json.load(f)


if __name__ == "__main__":
    a = sys.argv[1:]
    d0 = next((x for x in a if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)), date.today().isoformat())
    day = load_day(d0, a)
    describe_fonts()
    print("Preparing Arabic text ...")
    try:
        day = arabic_day(day)
    except RuntimeError as e:
        sys.exit(str(e))
    for p in render_day(day, os.path.join(HERE, "output", d0)):
        print("saved", p)
