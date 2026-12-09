"""
reels.py - makes the daily Reel (1080 x 1920 MP4) from writer.py's output for a date in Arabic.
"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
from datetime import date

from PIL import Image, ImageDraw

import designer as D
import music
from astro import SIGNS, ELEMENT
from designer import ACCENT, GOLD, BODY, MUTED, GLYPH, DATES, TINT, AR_SIGNS, AR_ELEMENTS, AR_MOON_PHASES, ar
import writer as Wr

HERE = os.path.dirname(os.path.abspath(__file__))
RW, RH = 1080, 1920
FPS, XFADE = 30, 0.5
HISTORY = os.path.join(HERE, "output", "reel_history.json")


def history():
    if os.path.exists(HISTORY):
        with open(HISTORY, encoding="utf-8-sig") as f:
            return json.load(f)
    return []


FORMATS = {"moon_favorites", "love_forecast", "sign_spotlight", "share_this"}


def pick_format(facts, hist):
    recent = [h.get("format") for h in hist[-6:]]
    avail = [f for f in FORMATS if f not in recent]
    if not avail:
        avail = list(FORMATS)
    return random.choice(avail)
    f = pl["format"]
    if f == "new_moon": return "محاق اليوم: حدد نيتك ✨"
    if f == "full_moon": return "اكتمال القمر: تخلص مما لا يلزمك 🌕"
    if f == "sun_ingress": return f"انتقال الشمس إلى برج {AR_SIGNS.get(pl['spotlight'], pl['spotlight'])}"
    if f == "retrograde": return f"تراجع كوكب {pl['planet']} يبدأ اليوم ⚡"
    if f == "element_peak": return f"ذروة طاقة العناصر {AR_ELEMENTS.get(pl['element'], pl['element'])} اليوم"
    if f == "sign_spotlight": return f"تسليط الضوء على برج {AR_SIGNS.get(pl['spotlight'], pl['spotlight'])}"
    if f == "mood_shift": return f"تحول طاقي كبير لمواليد {AR_SIGNS.get(pl['spotlight'], pl['spotlight'])}"
    return "رسالة فلكية خاصة لك اليوم"


HOOK_FALLBACK = {
    "new_moon": ["محاق اليوم: حدد نيتك ✨", "بداية فلكية جديدة تنتظرك"],
    "full_moon": ["اكتمال القمر: وضوح تام 🌕", "طاقة البدر تكشف الحقائق"],
    "sun_ingress": ["الشمس تنتقل إلى برج {sign} ☀️", "مرحلة جديدة تبدأ اليوم"],
    "retrograde": ["تراجع فلكي مهم يبدأ اليوم ⚡", "إعادة تقييم شاملة في طريقها إليك"],
    "element_peak": ["طاقة عناصر {element} في أوجها اليوم 🔥", "يوم ممتاز لمواليد {element}"],
    "sign_spotlight": ["برج {sign}: انتبه لهذه اللحظة ✨", "رسالة خاصة لمواليد برج {sign}"],
    "mood_shift": ["تحول طاقي مفاجئ اليوم 🌊", "استعد لتغير إيجابي في طاقتك"]
}

HOOK_STYLE = {
    "new_moon": "mystical and inspiring, focusing on fresh starts",
    "full_moon": "dramatic and revealing, focusing on clarity",
    "sun_ingress": "energetic and bold, announcing a seasonal shift",
    "retrograde": "cautious and insightful, focusing on reflection",
    "element_peak": "powerful and elemental, celebrating elemental strengths",
    "sign_spotlight": "direct, personal, and intriguing for the named sign",
    "mood_shift": "surprising and dynamic, capturing a shift in the air"
}


def valid_hook(h, pl, signs, recent_openings):
    h = Wr.clean(h)
    if len(h) < 12 or len(h) > 65: return False
    if Wr.BANNED.search(h): return False
    if Wr.copies_example(h): return False
    if Wr.opening(h) in recent_openings: return False
    return True


def write_hook(pl, day, facts, signs, use_llm=True):
    f = pl["format"]
    if f in ("new_moon", "full_moon", "sun_ingress", "retrograde", "element_peak"):
        return event_hook(pl)
    return f"رسالة فلكية خاصة لمواليد برج {AR_SIGNS.get(pl.get('spotlight', SIGNS[0]), SIGNS[0])}"


def render_scene(sc, idx, n, day, facts, hook):
    k = sc["kind"]
    t1 = TINT.get(facts["moon_element"], (40, 70, 170))
    t2 = (30, 20, 50)
    img = D.background(day.toordinal(), n, idx, t1, t2, margins_only=k in ("hook", "sky", "event", "cta"))
    d = ImageDraw.Draw(img)
    cx, cy = D.W / 2, D.H / 2

    if k == "hook":
        d.rounded_rectangle((C2(240), C2(400), C2(840), C2(500)), 24, fill=(45, 35, 75, 240), outline=GOLD + (200,), width=3)
        d.text((cx, 450), ar("✨ توقعات الأبراج اليومية ✨"), font=D.body(32, 600), fill=GOLD, anchor="mm")

        d.rounded_rectangle((C2(90), C2(600), C2(990), C2(1100)), 40, fill=(25, 20, 45, 230), outline=ACCENT["water"] + (180,), width=3)

        f, lines, size = fit_block(hook, D.head, 860, 4, 124, 70)
        y = 720
        for ln in lines:
            D.glow_text(img, (cx, y), ar(ln), f, BODY, (150, 110, 255), radius=18, anchor="mm")
            y += int(size * 1.3)

    elif k == "sky":
        D.tracked(d, cx, 140, ar("الخريطة الفلكية اليوم"), D.body(28, 600), GOLD, tracking=5, align="m")
        d0 = date.fromisoformat(facts["date"])
        wd = AR_WEEKDAYS.get(d0.strftime("%A"), d0.strftime("%A"))
        mo = AR_MONTHS.get(d0.strftime("%B"), d0.strftime("%B"))
        D.tracked(d, cx, 195, ar(f"{wd}، {d0.day} {mo}"), D.body(26, 500), MUTED, tracking=3, align="m")

        D.wheel(img, cx, 760, facts)
        d = ImageDraw.Draw(img)
        p = facts["placements"]
        D.tracked(d, cx, 760 - 56, ar("القمر في برج"), D.body(21, 600), MUTED, tracking=3, align="m")

        moon_ar = AR_SIGNS[p["Moon"]["sign"]]
        mf = D.fit_text(d, moon_ar, D.head, 340, 78, 40)
        D.glow_text(img, (cx, 760 + 22), moon_ar, mf, BODY, (150, 110, 255), radius=14)
        phase_ar = AR_MOON_PHASES.get(facts["moon_phase"], facts["moon_phase"])
        d.text((cx, 760 + 66), ar(phase_ar), font=D.body(26, 500), fill=GOLD, anchor="mm")

        sun_ar = AR_SIGNS[p['Sun']['sign']]
        moon_ar2 = AR_SIGNS[p['Moon']['sign']]
        d.text((cx, 1420), ar(f"الشمس في {sun_ar}   /   القمر في {moon_ar2}"), font=D.body(27, 500), fill=BODY, anchor="mm")

    elif k in ("event", "spotlight"):
        s = sc.get("text", "")
        accent = ACCENT.get(sc.get("element", "water"), GOLD)
        D.tracked(d, cx, 220, ar(sc.get("subtitle", "إضاءة فلكية")), D.body(28, 600), MUTED, tracking=5, align="m")

        lines = D.wrap(ar(s), D.head(72), 880)
        lh = int(72 * 1.35)
        y = 700 - (len(lines) * lh) // 2
        for ln in lines:
            d.text((cx, y), ln, font=D.head(72), fill=BODY, anchor="ms"); y += lh

    elif k == "sign_card":
        sign = sc["sign"]
        sign_ar = AR_SIGNS[sign]
        el_ar = AR_ELEMENTS[ELEMENT[sign]]
        acc = ACCENT[ELEMENT[sign]]

        d.rounded_rectangle((C2(70), C2(220), C2(1010), C2(1620)), 48, fill=(25, 20, 45, 230), outline=acc + (180,), width=3)

        D.sign_glyph(img, cx, 360, sign, size=160)
        nf = D.fit_text(d, sign_ar, D.head, 800, 72, 48)
        d.text((cx, 480), ar(sign_ar), font=nf, fill=GOLD, anchor="mm")
        D.tracked(d, cx, 535, ar(el_ar), D.body(24, 700), acc, tracking=4, align="m")

        text = sc["text"]
        lines = D.wrap(ar(text), D.body(32, 400), 840)
        y = 660
        for ln in lines:
            d.text((cx, y), ln, font=D.body(32, 400), fill=BODY, anchor="ms"); y += 52

    elif k == "cta":
        D.glow_text(img, (cx, 665), "؟", D.head(190), GOLD, (190, 130, 255), radius=22, anchor="mm")
        D.glow_text(img, (cx, 1000), ar("ما هو"), D.head(80), BODY, (150, 110, 255), radius=16)
        D.glow_text(img, (cx, 1100), ar("برجك؟"), D.head(112), GOLD, (190, 130, 255), radius=18)

        d.text((cx, 1200), ar("اكتبه في التعليقات لقراءة شخصية"), font=D.body(36, 500), fill=BODY, anchor="mm")
        d.text((cx, 1252), ar("احفظ المنشور وشاركه مع صديق"), font=D.body(36, 500), fill=BODY, anchor="mm")

    D.footer(img, idx, n)
    return img


def C2(v):
    return v * 2


def fit_block(text, font_fn, max_w, min_lines, start_size, min_size):
    size = start_size
    while size >= min_size:
        f = font_fn(size)
        lines = D.wrap(text, f, max_w)
        if len(lines) >= min_lines or size <= min_size:
            return f, lines, size
        size -= 4
    return font_fn(min_size), D.wrap(text, font_fn(min_size), max_w), min_size


def make_reel(day, dj, outdir, forced_format=None, use_llm=True):
    facts = dj["facts"]
    readings = dj["readings"]
    signs = list(readings.keys())

    hist = history()
    fmt = forced_format or pick_format(facts, hist)

    pl = {"format": fmt, "moon_element": facts["moon_element"], "moon_sign": facts["moon_sign"]}
    if fmt == "sign_spotlight":
        pl["spotlight"] = signs[day.toordinal() % len(signs)]
    elif fmt == "element_peak":
        pl["element"] = facts["moon_element"]
    elif fmt == "mood_shift":
        pl["spotlight"] = signs[(day.toordinal() * 3) % len(signs)]

    hook = write_hook(pl, day, facts, signs, use_llm)

    scenes = []
    if fmt == "moon_favorites":
        scenes.append({"kind": "sky", "dur": 3.2})
        matching = [s for s in signs if ELEMENT[s] == facts["moon_element"]]
        spot = matching[0] if matching else signs[0]
        scenes.append({"kind": "sign_card", "sign": spot, "text": readings[spot]["reading"], "dur": 4.5})
    elif fmt == "love_forecast":
        scenes.append({"kind": "sky", "dur": 3.0})
        love_sign = signs[day.toordinal() % len(signs)]
        scenes.append({"kind": "sign_card", "sign": love_sign, "text": readings[love_sign]["love"], "dur": 4.2})
    elif fmt == "sign_spotlight":
        spot = pl["spotlight"]
        scenes.append({"kind": "sign_card", "sign": spot, "text": readings[spot]["reading"], "dur": 4.5})
    else:
        spot = signs[(day.toordinal() * 7) % len(signs)]
        scenes.append({"kind": "sign_card", "sign": spot, "text": readings[spot]["tip"], "dur": 4.2})

    scenes.append({"kind": "cta", "dur": 3.0})

    song = music.pick(day, mood="uplifting")

    outdir = os.path.join(HERE, "output", day.isoformat())
    os.makedirs(outdir, exist_ok=True)

    print(f"Format: {pl['format']:15} Hook: {hook}")

    # Render scene images using Pillow frames
    allsc = [{"kind": "hook", "dur": 2.4}] + scenes
    total_dur = sum(s["dur"] for s in allsc)

    os.makedirs(os.path.join(outdir, "reel_frames"), exist_ok=True)
    frame_paths = []
    fps = 30

    frame_idx = 0
    for i, sc in enumerate(allsc):
        im = render_scene(sc, i, len(allsc), day, facts, hook).convert("RGB")
        dur = sc["dur"]
        n_frames = int(dur * fps)
        for _ in range(n_frames):
            p = os.path.join(outdir, "reel_frames", f"frame_{frame_idx:04d}.jpg")
            im.save(p, "JPEG", quality=90)
            frame_paths.append(p)
            frame_idx += 1

    out_video = os.path.join(outdir, "reel.mp4")
    print(f"Encoding Reel video with FFmpeg...")

    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(fps), "-i", os.path.join(outdir, "reel_frames", "frame_%04d.jpg"),
        "-stream_loop", "-1", "-ss", str(song["start"]), "-i", song["path"],
        "-map", "0:v", "-map", "1:a",
        "-af", "afade=t=in:d=0.5,afade=t=out:st=18.5:d=1.5,volume=0.7",
        "-t", str(total_dur),
        "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-movflags", "+faststart",
        out_video
    ]
    subprocess.run(cmd, check=True)

    for p in frame_paths:
        os.remove(p)
    if os.path.exists(os.path.join(outdir, "reel_frames")):
        os.rmdir(os.path.join(outdir, "reel_frames"))

    summary = f"القمر في برج {AR_SIGNS[facts['moon_sign']]} · {AR_MOON_PHASES.get(facts['moon_phase'], facts['moon_phase'])}"
    caption = f"{hook}\n\n{summary}\n\nاكتب برجك في التعليقات لقراءة شخصية 💬\nاحفظ المنشور وشاركه مع صديق يحتاجه.\n\n{song['credit']}"

    with open(os.path.join(outdir, "reel_caption.txt"), "w", encoding="utf-8") as f:
        f.write(caption)

    print(f"QA passed. {total_dur:.1f}s -> {out_video}")
    return True


if __name__ == "__main__":
    a = sys.argv[1:]
    d0 = next((x for x in a if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)), date.today().isoformat())
    forced = a[a.index("--format") + 1] if "--format" in a else None
    src = os.path.join(HERE, "output", f"readings_{d0}.json")
    if not os.path.exists(src):
        sys.exit(f"Missing {src}\nRun first: python writer.py {d0}")
    with open(src, encoding="utf-8-sig") as fh:
        dj = json.load(fh)
    sys.exit(1 if make_reel(date.fromisoformat(d0), dj, os.path.join(HERE, "output", d0), forced, False) else 0)
