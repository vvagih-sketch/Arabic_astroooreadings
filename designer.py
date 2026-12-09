"""
designer.py - renders the daily carousel (1080 x 1350 JPEGs) from writer.py's JSON in Arabic.
"""
import glob
import json
import math
import os
import sys
from datetime import date

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

from astro import SIGNS, ELEMENT

W, H = 1080, 1350
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")

HANDLE = "@astroooreadings_arabic"
TELEGRAM_LINE = ""

GOLD = (233, 207, 148)
BODY = (244, 240, 255)
MUTED = (178, 170, 214)
ACCENT = {"fire": (255, 140, 96), "earth": (132, 208, 142),
          "air": (130, 196, 255), "water": (196, 150, 255)}
TINT = {"fire": (190, 64, 44), "earth": (38, 120, 76),
        "air": (46, 104, 200), "water": (110, 56, 190)}

DATES = {
    "Aries": "Mar 21 - Apr 19", "Taurus": "Apr 20 - May 20", "Gemini": "May 21 - Jun 20",
    "Cancer": "Jun 21 - Jul 22", "Leo": "Jul 23 - Aug 22", "Virgo": "Aug 23 - Sep 22",
    "Libra": "Sep 23 - Oct 22", "Scorpio": "Oct 23 - Nov 21", "Sagittarius": "Nov 22 - Dec 21",
    "Capricorn": "Dec 22 - Jan 19", "Aquarius": "Jan 20 - Feb 18", "Pisces": "Feb 19 - Mar 20"
}

AR_SIGNS = {
    "Aries": "الحمل", "Taurus": "الثور", "Gemini": "الجوزاء", "Cancer": "السرطان",
    "Leo": "الأسد", "Virgo": "العذراء", "Libra": "الميزان", "Scorpio": "العقرب",
    "Sagittarius": "القوس", "Capricorn": "الجدي", "Aquarius": "الدلو", "Pisces": "الحوت"
}

AR_ELEMENTS = {"fire": "ناري", "earth": "ترابي", "air": "هوائي", "water": "مائي"}

AR_MOON_PHASES = {
    "New Moon": "محاق", "Full Moon": "بدر", "First Quarter": "تربيع أول", "Last Quarter": "تربيع أخير",
    "Waxing Crescent": "هلال متنامي", "Waning Crescent": "هلال متناقص", "Waxing Gibbous": "أحدب متنامي", "Waning Gibbous": "أحدب متناقص"
}

AR_MONTHS = {
    "January": "يناير", "February": "فبراير", "March": "مارس", "April": "أبريل",
    "May": "مايو", "June": "يونيو", "July": "يوليو", "August": "أغسطس",
    "September": "سبتمبر", "October": "أكتوبر", "November": "نوفمبر", "December": "ديسمبر"
}

AR_WEEKDAYS = {
    "Monday": "الإثنين", "Tuesday": "الثلاثاء", "Wednesday": "الأربعاء", "Thursday": "الخميس",
    "Friday": "الجمعة", "Saturday": "السبت", "Sunday": "الأحد"
}


def ar(text):
    if not text or not isinstance(text, str):
        return ""
    try:
        return get_display(arabic_reshaper.reshape(str(text)))
    except Exception:
        return str(text)


GLYPH = {s: chr(0x2648 + i) for i, s in enumerate(SIGNS)}
PAIRS = [SIGNS[i:i + 2] for i in range(0, 12, 2)]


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


def _sized(path, size, weight=None):
    f = ImageFont.truetype(path, size)
    if weight:
        try:
            axes = f.get_variation_axes()
            lo, hi = axes[0]["minimum"], axes[0]["maximum"]
            f.set_variation_by_axes([max(lo, min(hi, weight))])
        except Exception:
            pass
    return f


def head(size):
    key = ("head", size)
    if key not in _cache:
        p = _first(["Harmattan-Bold.ttf", "Harmattan-SemiBold.ttf", "Harmattan-Regular.ttf"], SEARCH) or \
            _first(["Cinzel*.ttf"], SEARCH) or \
            _first(["georgiab.ttf", "timesbd.ttf"], [WIN, LIN])
        _cache[key] = _sized(p, size, 700)
    return _cache[key]


def body(size, weight=400):
    key = ("body", size, weight)
    if key not in _cache:
        p = _first(["Harmattan-Regular.ttf", "Harmattan-Medium.ttf", "Harmattan-Bold.ttf"], SEARCH) or \
            _first(["Montserrat*.ttf"], SEARCH) or \
            _first(["segoeui.ttf", "arial.ttf"], [WIN, LIN])
        _cache[key] = _sized(p, size, weight)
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
            if p and _glyph_ok(ImageFont.truetype(p, 40)):
                _cache[key] = ImageFont.truetype(p, size)
                break
        else:
            raise SystemExit("No font with zodiac symbols found.")
    return _cache[key]


def tracked(draw, x, y, text, font, fill, tracking=0, align="l"):
    text = ar(text)
    ws = [font.getlength(c) for c in text]
    total = sum(ws) + tracking * (len(text) - 1)
    x = x - (total / 2 if align == "m" else total if align == "r" else 0)
    for c, w_ in zip(text, ws):
        draw.text((x, y), c, font=font, fill=fill, anchor="ls")
        x += w_ + tracking
    return total


def fit_text(draw, text, font_fn, max_w, start, minimum, step=2):
    size = start
    text = ar(text)
    while size > minimum and max(font_fn(size).getlength(w_) for w_ in text.split()) > max_w:
        size -= step
    return font_fn(size)


def wrap(text, font, max_w):
    text = ar(text)
    lines, cur = [], ""
    for w_ in text.split():
        test = (cur + " " + w_).strip()
        if font.getlength(test) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur); cur = w_
    return lines + ([cur] if cur else [])


def glow_text(img, xy, text, font, fill, glow, radius=14, anchor="ms"):
    text = ar(text)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, font=font, fill=glow + (190,), anchor=anchor)
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(radius)))
    ImageDraw.Draw(img).text(xy, text, font=font, fill=fill, anchor=anchor)


def sparkle(draw, cx, cy, r, fill):
    pts = []
    for i in range(8):
        ang = math.pi / 4 * i
        rad = r if i % 2 == 0 else r * 0.22
        pts.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
    draw.polygon(pts, fill=fill)


def overlay():
    return Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))


def merge(img, ov):
    img.alpha_composite(ov.resize((W, H), Image.LANCZOS))


def background(seed, n_slides, idx, tint_top, tint_bot, margins_only=False):
    rng = np.random.default_rng(seed)
    img = Image.new("RGBA", (W, H), (15, 12, 28, 255))
    base = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    d = ImageDraw.Draw(base)
    d.rectangle((0, 0, W, H), fill=tint_top)
    img = Image.blend(img, base, 0.22)
    ov = overlay(); od = ImageDraw.Draw(ov)

    # stars
    for _ in range(120):
        x = rng.integers(0, W * 2); y = rng.integers(0, H * 2)
        r = rng.integers(1, 4); a = rng.integers(60, 220)
        od.ellipse((x, y, x + r * 2, y + r * 2), fill=(255, 255, 255, a))

    for cx, cy in [(rng.integers(100, W * 2 - 100), rng.integers(100, H * 2 - 100)) for _ in range(4)]:
        sparkle(od, cx, cy, rng.integers(16, 32), (255, 255, 255, 190))

    merge(img, ov)

    # frame
    ov = overlay(); od = ImageDraw.Draw(ov)
    pad = 32
    od.rounded_rectangle((pad * 2, pad * 2, (W - pad) * 2, (H - pad) * 2), 48, outline=GOLD + (160,), width=3)
    merge(img, ov)
    return img


def footer(img, idx, n):
    d = ImageDraw.Draw(img)
    tracked(d, 54, H - 54, ar(HANDLE), body(20, 600), MUTED, tracking=3)
    tracked(d, W - 54, H - 54, f"{idx + 1} / {n}", body(20, 600), MUTED, tracking=2, align="r")


def pill(img, right_x, y, text, col, right=False):
    f = body(20, 700)
    text = ar(text)
    tw = f.getlength(text)
    w_ = tw + 32; h_ = 36
    x0 = right_x - w_ if right else right_x
    ov = overlay(); od = ImageDraw.Draw(ov)
    od.rounded_rectangle((C2(x0), C2(y), C2(x0 + w_), C2(y + h_)), 36, fill=col + (50,), outline=col + (200,), width=2)
    merge(img, ov)
    d = ImageDraw.Draw(img)
    d.text((x0 + 16, y + 18), text, font=f, fill=GOLD, anchor="lm")


def wheel(img, cx, cy, facts):
    p = facts["placements"]
    ov = overlay(); od = ImageDraw.Draw(ov)
    r = 180
    od.ellipse((C2(cx - r), C2(cy - r), C2(cx + r), C2(cy + r)), outline=GOLD + (90,), width=3)
    for i, s in enumerate(SIGNS):
        ang = math.radians(i * 30 - 90)
        od.line((C2(cx), C2(cy), C2(cx + r * math.cos(ang)), C2(cy + r * math.sin(ang))), fill=GOLD + (50,), width=2)
    merge(img, ov)
    d = ImageDraw.Draw(img)
    for i, s in enumerate(SIGNS):
        ang = math.radians(i * 30 - 75)
        tr = r + 32
        tx = cx + tr * math.cos(ang); ty = cy + tr * math.sin(ang)
        ar_sign = ar(AR_SIGNS[s])
        d.text((tx, ty), ar_sign, font=body(20, 600), fill=GOLD, anchor="mm")

    # sun & moon indicators
    for body_name, col in (("Sun", (255, 220, 100)), ("Moon", (200, 180, 255))):
        pl = p[body_name]
        si = SIGNS.index(pl["sign"])
        deg = pl["degree"]
        ang = math.radians(si * 30 + deg - 90)
        pr = r * 0.72
        px = cx + pr * math.cos(ang); py = cy + pr * math.sin(ang)
        ov = overlay(); od = ImageDraw.Draw(ov)
        od.ellipse((C2(px - 14), C2(py - 14), C2(px + 14), C2(py + 14)), fill=col + (255,))
        merge(img, ov)


def sign_glyph(img, cx, cy, sign, size=112):
    acc = ACCENT[ELEMENT[sign]]
    glow_text(img, (cx, cy + 2), GLYPH[sign], glyph_font(int(size * 0.5)), acc, acc, radius=10, anchor="mm")


def sign_block(img, box, sign, r):
    acc = ACCENT[ELEMENT[sign]]
    x0, y0, x1, y1 = box
    pad = 42
    ov = overlay(); od = ImageDraw.Draw(ov)
    od.rounded_rectangle((C2(x0), C2(y0), C2(x1), C2(y1)), 40, fill=(25, 20, 45, 210), outline=acc + (120,), width=2)
    merge(img, ov)

    d = ImageDraw.Draw(img)
    sign_glyph(img, x0 + pad + 56, y0 + 40 + 56, sign)
    ar_sign = ar(AR_SIGNS[sign])
    nf = fit_text(d, ar_sign, head, x1 - pad - (x0 + pad + 118), 52, 32)
    d.text((x0 + pad + 118, y0 + 40 + 62), ar_sign, font=nf, fill=GOLD, anchor="ls")

    # date range and element pill
    el_ar = AR_ELEMENTS[ELEMENT[sign]]
    pill(img, x1 - pad, y0 + 40 + 36, el_ar, acc, right=True)

    y = y0 + 40 + 130
    inner_w = x1 - x0 - pad * 2

    rf = body(25, 400); sf = body(21, 500)
    rl, ll, tl = wrap(r["reading"], rf, inner_w), wrap(r["love"], sf, inner_w - 120), wrap(r["tip"], sf, inner_w - 120)

    for ln in rl:
        d.text((x0 + pad, y), ln, font=rf, fill=BODY, anchor="ls"); y += int(25 * 1.42)
    y += 14

    # love & tip
    for label, lines, col in (("عاطفياً", ll, GOLD), ("نصيحة", tl, MUTED)):
        d.text((x0 + pad, y), ar(label + ":"), font=sf, fill=col, anchor="ls")
        for i, ln in enumerate(lines):
            d.text((x0 + pad + 90, y + (0 if i == 0 else i * int(sf.size * 1.4))), ln, font=sf, fill=BODY, anchor="ls")
        y += max(1, len(lines)) * int(sf.size * 1.4) + 10


def slide_signs(day, idx, n, pair):
    seed = date.fromisoformat(day["date"]).toordinal()
    img = background(seed, n, idx, TINT[ELEMENT[pair[0]]], TINT[ELEMENT[pair[1]]])
    sign_block(img, (45, 48, W - 45, 598), pair[0], day["readings"][pair[0]])
    sign_block(img, (45, 628, W - 45, 1178), pair[1], day["readings"][pair[1]])
    footer(img, idx, n)
    return img


def next_sign(s):
    return SIGNS[(SIGNS.index(s) + 1) % 12]


def slide_cover(day, n):
    facts = day["facts"]; d0 = date.fromisoformat(day["date"]); seed = d0.toordinal()
    img = background(seed, n, 0, (96, 60, 190), (40, 70, 170), margins_only=True)
    d = ImageDraw.Draw(img)
    tracked(d, W / 2, 100, ar("برجك اليومي الفلكي"), body(28, 600), GOLD, tracking=5, align="m")

    wd = AR_WEEKDAYS.get(d0.strftime("%A"), d0.strftime("%A"))
    mo = AR_MONTHS.get(d0.strftime("%B"), d0.strftime("%B"))
    tracked(d, W / 2, 158, ar(wd), body(26, 500), MUTED, tracking=3, align="m")

    glow_text(img, (W / 2, 330), str(d0.day), head(196), BODY, (150, 110, 255), radius=22)
    tracked(d, W / 2, 395, ar(f"{mo} {d0.year}"), head(44), GOLD, tracking=4, align="m")

    cx, cy = W / 2, 770
    wheel(img, cx, cy, facts)
    d = ImageDraw.Draw(img)
    p = facts["placements"]
    tracked(d, cx, cy - 56, ar("القمر في برج"), body(21, 600), MUTED, tracking=3, align="m")

    moon_sign_ar = AR_SIGNS[p["Moon"]["sign"]]
    mf = fit_text(d, moon_sign_ar, head, 340, 78, 40)
    glow_text(img, (cx, cy + 22), moon_sign_ar, mf, BODY, (150, 110, 255), radius=14)

    phase_ar = AR_MOON_PHASES.get(facts["moon_phase"], facts["moon_phase"])
    d.text((cx, cy + 66), ar(phase_ar), font=body(26, 500), fill=GOLD, anchor="mm")

    ly = 1108
    ov = overlay(); od = ImageDraw.Draw(ov)
    od.ellipse((C2(W / 2 - 300), C2(ly - 9), C2(W / 2 - 282), C2(ly + 9)), fill=GOLD + (255,))
    od.ellipse((C2(W / 2 + 18), C2(ly - 9), C2(W / 2 + 36), C2(ly + 9)), fill=(238, 240, 255, 255))
    merge(img, ov)

    d = ImageDraw.Draw(img)
    sun_sign_ar = AR_SIGNS[p['Sun']['sign']]
    moon_sign_ar2 = AR_SIGNS[p['Moon']['sign']]
    d.text((W / 2 - 270, ly), ar(f"الشمس في {sun_sign_ar}"), font=body(25, 500), fill=BODY, anchor="lm")
    d.text((W / 2 + 48, ly), ar(f"القمر في {moon_sign_ar2}"), font=body(25, 500), fill=BODY, anchor="lm")

    notes = []
    if facts["retrograde"]:
        ret_signs = [AR_SIGNS.get(x, x) for x in facts["retrograde"][:4]]
        notes.append("تراجع الكواكب: " + " / ".join(ret_signs))
    if facts["new_moon_today"]:
        notes.append("محاق جديد اليوم")
    if facts["full_moon_today"]:
        notes.append("بدر كامل اليوم")
        
    for i, t in enumerate(notes[:2]):
        tracked(d, W / 2, 1170 + i * 40, ar(t), body(21, 600), MUTED, tracking=2, align="m")

    tw = tracked(d, W / 2 - 34, 1272, ar("اسحب لتعرف برجك"), body(24, 700), GOLD, tracking=3, align="m")
    ov = overlay(); od = ImageDraw.Draw(ov)
    x, y = (W / 2 - 34 + tw / 2 + 62) * 2, 1264 * 2
    od.line((x - 44, y, x + 6, y), fill=GOLD + (230,), width=5)
    od.line((x - 10, y - 14, x + 6, y), fill=GOLD + (230,), width=5)
    od.line((x - 10, y + 14, x + 6, y), fill=GOLD + (230,), width=5)
    merge(img, ov)
    return img


def C2(v):
    return v * 2


def slide_cta(day, idx, n):
    seed = date.fromisoformat(day["date"]).toordinal()
    img = background(seed, n, idx, (120, 70, 200), (190, 130, 60))
    d = ImageDraw.Draw(img)
    ov = overlay(); od = ImageDraw.Draw(ov)
    cx, cy = W // 2, 400
    for rr, a in ((150, 200), (190, 100), (230, 50)):
        od.ellipse((C2(cx - rr), C2(cy - rr), C2(cx + rr), C2(cy + rr)), outline=GOLD + (a,), width=3)
    merge(img, ov)

    glow_text(img, (cx, cy + 40), "؟", head(240), GOLD, (190, 130, 255), radius=24, anchor="mm")
    glow_text(img, (W / 2, 720), ar("ما هو"), head(84), BODY, (150, 110, 255), radius=16)
    glow_text(img, (W / 2, 820), ar("برجك؟"), head(120), GOLD, (190, 130, 255), radius=18)

    for i, ln in enumerate((ar("اكتبه في التعليقات أدناه"), ar("واحصل على قراءتك الشخصية"))):
        d.text((W / 2, 905 + i * 52), ln, font=body(36, 500), fill=BODY, anchor="mm")

    labels = ["حفظ", "مشاركة", "متابعة"]
    f = body(26, 700)
    widths = [sum(f.getlength(c) for c in ar(t)) + 20 + 64 for t in labels]
    gap = 22; x = W / 2 - (sum(widths) + gap * 2) / 2
    ov = overlay(); od = ImageDraw.Draw(ov)
    for t, w_ in zip(labels, widths):
        od.rounded_rectangle((C2(x), C2(1020), C2(x + w_), C2(1080)), 60, fill=GOLD + (36,), outline=GOLD + (200,), width=3)
        x += w_ + gap
    merge(img, ov)
    d = ImageDraw.Draw(img); x = W / 2 - (sum(widths) + gap * 2) / 2
    for t, w_ in zip(labels, widths):
        tracked(d, x + w_ / 2, 1058, t, f, GOLD, tracking=2, align="m"); x += w_ + gap

    tracked(d, W / 2, 1196, ar("للترفيه فقط"), body(18, 600), (140, 132, 180), tracking=2, align="m")
    footer(img, idx, n)
    return img


def caption(day):
    d0 = date.fromisoformat(day["date"]); f = day["facts"]
    wd = AR_WEEKDAYS.get(d0.strftime("%A"), d0.strftime("%A"))
    mo = AR_MONTHS.get(d0.strftime("%B"), d0.strftime("%B"))
    moon_ar = AR_SIGNS.get(f['moon_sign'], f['moon_sign'])
    phase_ar = AR_MOON_PHASES.get(f['moon_phase'], f['moon_phase'])

    lines = [f"برجك اليومي ليوم {wd}، {d0.day} {mo} ✨",
             f"القمر في برج {moon_ar} · {phase_ar}", "",
             "اسحب لتعرف برجك، ثم اترك تعليقاً لقراءة شخصية 💬",
             "احفظ المنشور وشاركه مع صديق يحتاجه.", "",
             "للترفيه فقط.", "",
             "#horoscope #dailyhoroscope #astrology #zodiac #zodiacsigns #horoscopetoday #astrologymemes #توقعات_الأبراج #الأبراج"]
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
    print("  body     :", name(body(30, 400)))
    print("  symbols  :", name(glyph_font(40)))
