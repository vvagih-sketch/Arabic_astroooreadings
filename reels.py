"""
reels.py (ARABIC) - makes the daily Arabic Reel (1080 x 1920 MP4) from the ENGLISH readings JSON.

It does NOT write anything new and does NOT import writer.py. It reads the English reel_script.json (the exact
format, hook and scene texts of the English reel) and translates it with Ollama (cached in output/translations_ar.json).

    python reels.py 2026-12-01      # needs output/readings_2026-12-01.json and output/2026-12-01/en_reel_script.json
    python reels.py 2026-12-01 --src ../english/output/readings_2026-12-01.json   # finds ../english/output/2026-12-01/reel_script.json
    python reels.py 2026-12-01 --script path/to/reel_script.json

Needs: ffmpeg on your PATH, Pillow, numpy, arabic-reshaper, python-bidi,
       designer.py (the Arabic one), music.py, astro.py in the same folder, tracks.json + audio/.
"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
from datetime import date

from PIL import ImageDraw

import designer as D
import music
from astro import SIGNS, ELEMENT
from designer import (ACCENT, GOLD, BODY, MUTED, TINT, AR_SIGNS, AR_DATES, AR_ELEMENTS_PL,
                      translate, weekday_ar, month_ar, moon_phase_ar)

HERE = os.path.dirname(os.path.abspath(__file__))
RW, RH = 1080, 1920
FPS, XFADE = 30, 0.5
HISTORY = os.path.join(HERE, "output", "reel_history.json")
ELEMENT_SIGNS = {e: [s for s in SIGNS if ELEMENT[s] == e] for e in ("fire", "earth", "air", "water")}
ROTATION = ["cosmic_weather", "moon_favorites", "love_forecast", "sign_spotlight",
            "share_this", "sign_spotlight", "cosmic_weather"]               # Mon..Sun (same as English)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2728]")

# =============================================================== English script -> Arabic script
# Nothing is regenerated here. The English reels.py already decided the format, hook and every scene text and
# saved them in reel_script.json; this file only translates that script, so both languages say the same thing.
LABELS = {"TODAY'S MOOD": "أجواء اليوم", "LATER TODAY": "لاحقاً اليوم", "EARLIER TODAY": "في وقت سابق اليوم",
          "IN THE SKY": "في السماء", "TRY THIS": "جرّب هذا", "TODAY'S SKY": "سماء اليوم", "FOR YOU": "لأجلك",
          "FOCUS": "تركيزك اليوم", "TODAY": "اليوم", "SELF": "لنفسك", "TIP": "نصيحة", "SEND THIS TO": "أرسل هذا إلى",
          "WHAT IT MEANS": "ماذا يعني ذلك", "DO THIS": "افعل هذا", "AVOID": "تجنب", "ASTRO ALERT": "تنبيه فلكي",
          "NEW MOON": "قمر جديد", "FULL MOON": "بدر كامل"}
_UP_SIGNS = {k.upper(): v for k, v in AR_SIGNS.items()}
_UP_PLANETS = {k.upper(): v for k, v in D.AR_PLANETS.items()}


def label_ar(label):
    """Translate an English scene label / event title with fixed Arabic wording (Ollama only for unknown ones)."""
    t = str(label).strip()
    if t in LABELS: return LABELS[t]
    if t in _UP_SIGNS: return _UP_SIGNS[t]
    m = re.fullmatch(r"(\w+) SEASON", t)
    if m and m.group(1) in _UP_SIGNS: return f"موسم {_UP_SIGNS[m.group(1)]}"
    m = re.fullmatch(r"(\w+) RETROGRADE", t)
    if m and m.group(1) in _UP_PLANETS: return f"تراجع {_UP_PLANETS[m.group(1)]}"
    m = re.fullmatch(r"(\w+) TURNS DIRECT", t)
    if m and m.group(1) in _UP_PLANETS: return f"{_UP_PLANETS[m.group(1)]} يعود إلى المسار المباشر"
    return translate(t.capitalize())


def load_english_script(d0, argv):
    """The English reel_script.json for this date (see sync_and_translate_today.py, which copies it)."""
    cands = []
    if "--script" in argv:
        cands.append(argv[argv.index("--script") + 1])
    cands.append(os.path.join(HERE, "output", d0, "en_reel_script.json"))
    if "--src" in argv:                                                    # <english>/output/readings_X.json -> <english>/output/X/reel_script.json
        cands.append(os.path.join(os.path.dirname(argv[argv.index("--src") + 1]), d0, "reel_script.json"))
    for p in cands:
        if os.path.exists(p):
            with open(p, encoding="utf-8-sig") as fh:
                return json.load(fh), p
    sys.exit("Missing the English reel script. Run the ENGLISH reels.py for this date first, then copy its\n"
             f"output/{d0}/reel_script.json to {os.path.join('output', d0, 'en_reel_script.json')} "
             "(sync_and_translate_today.py does this), or pass --script <path>.")


def arabic_script(es, facts):
    """-> (plan, hook_ar, scenes_ar, signs, summary_ar) built only from the English script."""
    pl = es["plan"]
    scenes, signs = [], []
    for sc in es["scenes"]:
        k = sc["kind"]
        out = {"kind": k, "dur": sc.get("dur", 3.0)}
        if sc.get("sign"):
            out["sign"] = sc["sign"]
            if sc["sign"] not in signs:
                signs.append(sc["sign"])
        if k in ("text", "sign"):
            out["label"] = label_ar(sc["label"])
            out["text"] = translate(sc["text"])
            out["dur"] = max(out["dur"], round(max(2.8, min(5.0, 1.6 + len(out["text"].split()) * 0.30)), 2))
        elif k == "event":
            out["title"] = label_ar(sc.get("title", ""))
            out["text"] = translate(sc.get("text", ""))
            out["dur"] = max(out["dur"], round(max(3.2, min(6.0, 1.8 + len(out["text"].split()) * 0.30)), 2))
        scenes.append(out)
    hook = translate(es["hook"])
    moon_ar = AR_SIGNS[facts["moon_sign"]]
    fmt = pl["format"]
    names = "، ".join(AR_SIGNS[s] for s in signs)
    if fmt == "cosmic_weather":
        summary = f"القمر في برج {moon_ar} - {moon_phase_ar(facts['moon_phase'])}"
    elif fmt == "moon_favorites":
        summary = f"القمر يدلل الأبراج {AR_ELEMENTS_PL[facts['moon_element']]} اليوم: {names}."
    elif fmt == "love_forecast":
        summary = f"تركيز اليوم: {names}."
    elif fmt == "sign_spotlight":
        summary = f"برج {names}: قراءتك لهذا اليوم."
    elif fmt == "share_this":
        summary = "أرسل هذا إلى البرج الذي يشبهه."
    else:
        title = next((s["title"] for s in scenes if s["kind"] == "event"), "تنبيه فلكي")
        summary = f"{title}: ماذا يعني لك."
    return pl, hook, scenes, signs, summary


def history():
    if os.path.exists(HISTORY):
        with open(HISTORY, encoding="utf-8-sig") as fh:
            return json.load(fh)
    return []


# =============================================================== scene artist
def fit_block(text, font_fn, max_w, max_lines, start, minimum):
    size = start
    while True:
        f = font_fn(size)
        lines = D.wrap(text, f, max_w)
        if (len(lines) <= max_lines and D.longest_word(text, f) <= max_w) or size <= minimum:
            return f, lines, size
        size -= 2


def tints(sc, facts):
    if sc["kind"] in ("sign",) or sc.get("sign"):
        t = TINT[ELEMENT[sc["sign"]]]
        return t, t
    if sc["kind"] == "sky":
        return TINT[facts["moon_element"]], (96, 60, 190)
    if sc["kind"] == "event":
        return (150, 90, 190), (60, 50, 150)
    return (96, 60, 190), (40, 70, 170)


def draw_card_text(img, cx, top, label, lines, f, accent):
    lh = int(f.size * 1.42)
    box_h = len(lines) * lh + 200
    D.glass_card(img, (90, top, RW - 90, top + box_h), accent)
    d = ImageDraw.Draw(img)
    D.tracked(d, cx, top + 90, label, D.body(30, 700), accent, tracking=8, align="m")
    y = top + 150 + int(f.size * 0.9)
    for ln in lines:
        D.dt(d, (cx, y), ln, f, BODY, "ms"); y += lh
    return box_h


def render_scene(sc, idx, n, day, facts, hook):
    k = sc["kind"]
    t1, t2 = tints(sc, facts)
    img = D.background(day.toordinal(), n, idx, t1, t2, margins_only=k in ("hook", "sky", "event", "cta"))
    d = ImageDraw.Draw(img)
    cx = RW // 2
    accent = ACCENT[ELEMENT[sc["sign"]]] if sc.get("sign") else (200, 170, 255)

    if k == "hook":
        D.tracked(d, cx, 330, "توقعات الأبراج اليومية", D.body(32, 600), GOLD, align="m")
        D.tracked(d, cx, 385, f"{weekday_ar(day)}  /  {day.day} {month_ar(day)}", D.body(28, 500), MUTED, align="m")
        f, lines, size = fit_block(hook, D.head, 860, 4, 112, 60)
        lh = int(f.size * 1.25)
        y0 = 940 - (len(lines) - 1) * lh // 2
        for i, ln in enumerate(lines):
            D.glow_text(img, (cx, y0 + i * lh), ln, f, BODY, (150, 110, 255), radius=18, anchor="mm")
        ov = D.overlay(); od = ImageDraw.Draw(ov)
        od.line(((cx - 90) * 2, (y0 - lh) * 2, (cx + 90) * 2, (y0 - lh) * 2), fill=GOLD + (200,), width=4)
        od.line(((cx - 90) * 2, (y0 + len(lines) * lh - lh // 2 + 40) * 2, (cx + 90) * 2, (y0 + len(lines) * lh - lh // 2 + 40) * 2), fill=GOLD + (200,), width=4)
        D.merge(img, ov)
    elif k == "sky":
        D.tracked(d, cx, 330, "سماء اليوم", D.body(32, 600), GOLD, align="m")
        D.wheel(img, cx, 940, facts)
        d = ImageDraw.Draw(img)
        p = facts["placements"]
        D.tracked(d, cx, 940 - 56, "القمر في برج", D.body(23, 600), MUTED, align="m")
        moon_name = AR_SIGNS[p["Moon"]["sign"]]
        mf = D.fit_text(d, moon_name, D.head, 340, 70, 36)
        D.glow_text(img, (cx, 940 + 22), moon_name, mf, BODY, (150, 110, 255), radius=14)
        D.dt(d, (cx, 940 + 66), moon_phase_ar(facts["moon_phase"]), D.body(27, 500), GOLD, "mm")
        D.dt(d, (cx, 1420), f"الشمس في برج {AR_SIGNS[p['Sun']['sign']]}   /   القمر في برج {AR_SIGNS[p['Moon']['sign']]}",
             D.body(29, 500), BODY, "mm")
        for i, t in enumerate(D.sky_notes(facts)[:2]):
            D.tracked(d, cx, 1490 + i * 44, t, D.body(24, 600), MUTED, align="m")
    elif k == "text":
        f, lines, size = fit_block(sc["text"], lambda s: D.body(s, 600), 780, 7, 56, 34)
        box_h = len(lines) * int(f.size * 1.42) + 200
        draw_card_text(img, cx, 960 - box_h // 2, sc["label"], lines, f, accent)
    elif k == "sign":
        s = sc["sign"]
        D.sign_glyph(img, cx, 560, s, 230)
        d = ImageDraw.Draw(img)
        nf = D.fit_text(d, AR_SIGNS[s], D.head, 860, 118, 60)
        D.glow_text(img, (cx, 830), AR_SIGNS[s], nf, GOLD, accent, radius=16)
        D.tracked(d, cx, 895, AR_DATES[s], D.body(26, 600), MUTED, align="m")
        f, lines, size = fit_block(sc["text"], lambda z: D.body(z, 600), 780, 5, 52, 34)
        draw_card_text(img, cx, 990, sc["label"], lines, f, accent)
    elif k == "event":
        D.tracked(d, cx, 600, "تنبيه فلكي", D.body(36, 700), GOLD, align="m")
        f, lines, size = fit_block(sc["title"], D.head, 860, 3, 112, 56)
        lh = int(f.size * 1.2)
        y0 = 900 - (len(lines) - 1) * lh // 2
        for i, ln in enumerate(lines):
            D.glow_text(img, (cx, y0 + i * lh), ln, f, BODY, (190, 130, 255), radius=20, anchor="mm")
        ov = D.overlay(); od = ImageDraw.Draw(ov)
        for rr, a in ((120, 120), (160, 60)):
            od.ellipse(((cx - rr) * 2, (1180 - rr) * 2, (cx + rr) * 2, (1180 + rr) * 2), outline=GOLD + (a,), width=3)
        D.sparkle(od, cx * 2, 1180 * 2, 60, GOLD + (230,))
        D.merge(img, ov)
    elif k == "cta":
        ov = D.overlay(); od = ImageDraw.Draw(ov)
        for rr, a in ((120, 200), (150, 100), (180, 50)):
            od.ellipse(((cx - rr) * 2, (640 - rr) * 2, (cx + rr) * 2, (640 + rr) * 2), outline=GOLD + (a,), width=3)
        D.merge(img, ov)
        D.glow_text(img, (cx, 665), "؟", D.head(180), GOLD, (190, 130, 255), radius=22, anchor="mm")
        D.glow_text(img, (cx, 1000), "ما هو", D.head(74), BODY, (150, 110, 255), radius=16)
        D.glow_text(img, (cx, 1115), "برجك؟", D.head(106), GOLD, (150, 110, 255), radius=18)
        d = ImageDraw.Draw(img)
        D.dt(d, (cx, 1205), "اكتبه في التعليقات", D.body(40, 500), BODY, "mm")
        D.dt(d, (cx, 1262), "لتحصل على قراءتك الشخصية", D.body(40, 500), BODY, "mm")
        labels = ["احفظ", "شارك", "تابع"]                # first label ends up on the right
        f = D.body(30, 700)
        widths = [D.text_w(f, t) + 64 for t in labels]
        gap = 22
        xs, x = [], cx + (sum(widths) + gap * 2) / 2
        for w in widths:
            xs.append(x - w); x -= w + gap
        ov = D.overlay(); od = ImageDraw.Draw(ov)
        for xx, w in zip(xs, widths):
            od.rounded_rectangle((xx * 2, 1330 * 2, (xx + w) * 2, 1390 * 2), 60, fill=GOLD + (36,), outline=GOLD + (200,), width=3)
        D.merge(img, ov)
        d = ImageDraw.Draw(img)
        for t, xx, w in zip(labels, xs, widths):
            D.tracked(d, xx + w / 2, 1370, t, f, GOLD, align="m")
    return img


def render_scenes(scenes, day, facts, hook, outdir):
    """Renders every scene PNG. designer.py is written for 1080x1350, so its height is switched to 1920 here."""
    old = D.H
    D.H = RH
    try:
        paths = []
        allsc = [{"kind": "hook", "dur": 2.4}] + scenes
        for i, sc in enumerate(allsc):
            im = render_scene(sc, i, len(allsc), day, facts, hook).convert("RGB")
            p = os.path.join(outdir, f"_scene{i}.png")
            im.save(p)
            if i == 0:
                im.save(os.path.join(outdir, "reel_cover.jpg"), "JPEG", quality=92)
            paths.append(p)
        return paths, [s["dur"] for s in allsc]
    finally:
        D.H = old


# =============================================================== editor (ffmpeg)
def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + r.stderr[-600:])
    return r


def build_reel(pngs, durs, music_path, music_start, out, music_vol=0.5):
    tmp = os.path.dirname(out)
    clips = []
    for i, (png, d) in enumerate(zip(pngs, durs)):
        clip, frames = os.path.join(tmp, f"_clip{i}.mp4"), int((d + XFADE) * FPS)
        vf = (f"scale=2160:-1,zoompan=z='min(zoom+0.0004,1.08)':d={frames}"
              f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={RW}x{RH}:fps={FPS},format=yuv420p")
        run(["ffmpeg", "-y", "-i", png, "-vf", vf, "-frames:v", str(frames),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", clip])
        clips.append(clip)
    inputs, graph, last, t = [], [], "[0:v]", 0.0
    for c in clips:
        inputs += ["-i", c]
    for i in range(1, len(clips)):
        t += durs[i - 1]
        graph.append(f"{last}[{i}:v]xfade=transition=fade:duration={XFADE}:offset={t:.2f}[v{i}]")
        last = f"[v{i}]"
    total = sum(durs) + XFADE
    af = f"afade=t=in:d=0.6,afade=t=out:st={total - 1.4:.2f}:d=1.4,volume={music_vol},loudnorm=I=-16:TP=-1.5"
    run(["ffmpeg", "-y", *inputs, "-stream_loop", "-1", "-ss", str(music_start), "-i", music_path,
         "-filter_complex", ";".join(graph), "-map", last, "-map", f"{len(clips)}:a", "-af", af,
         "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-pix_fmt", "yuv420p",
         "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-movflags", "+faststart", out])
    for c in clips:
        os.remove(c)
    return total


# =============================================================== QA
def qa_check(path):
    errs = []
    try:
        p = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-print_format", "json",
                                                "-show_streams", "-show_format", path]))
    except Exception as e:
        return [f"cannot read video ({e.__class__.__name__})"]
    v = next((s for s in p["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in p["streams"] if s["codec_type"] == "audio"), None)
    dur, size = float(p["format"]["duration"]), int(p["format"]["size"])
    if not v or (v["width"], v["height"]) != (RW, RH): errs.append("resolution is not 1080x1920")
    if v and v["codec_name"] != "h264": errs.append("video codec is not h264")
    if a is None or a["codec_name"] != "aac": errs.append("audio missing or not aac")
    if not 7 <= dur <= 40: errs.append(f"duration {dur:.1f}s is outside 7-40s")
    if size > 40_000_000: errs.append(f"file is {size / 1e6:.0f} MB (max 40)")
    if a is not None:                                            # catch silent or broken music
        r = subprocess.run(["ffmpeg", "-i", path, "-af", "volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True)
        m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", r.stderr)
        if not m or float(m.group(1)) < -45:
            errs.append("audio is silent (check the music file and start time)")
    with open(path, "rb") as fh:                                 # moov atom near the start = Instagram-friendly
        if b"moov" not in fh.read(65536):
            errs.append("moov atom not at the start of the file")
    return errs


# =============================================================== caption + driver
def hashtags(pl, signs):
    tags = ["#توقعات_الأبراج", "#الأبراج", "#برجك_اليوم", "#حظك_اليوم", "#فلك", "#أبراج", "#ريلز"]
    tags += [f"#برج_{AR_SIGNS[s]}" for s in signs[:1]]
    if pl["format"] == "event_alert":
        tags.append("#تنبيه_فلكي")
    return " ".join(tags[:8])


def build_caption(hook, summary, credit, pl, signs):
    cta = ["اكتب برجك في التعليقات لقراءة شخصية \U0001F4AC", "ما هو برجك؟ أخبرني في التعليقات \u2728"][len(hook) % 2]
    return (f"{hook}\n\n{summary}\n\n{cta}\nاحفظ الفيديو وأرسله إلى صديق يحتاجه.\n\n"
            f"للترفيه فقط.\n\n{credit}\n\n{hashtags(pl, signs)}")


def make_reel(day, dj, es, outdir):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.exit("ffmpeg was not found. Install it (PowerShell: winget install Gyan.FFmpeg), then reopen PowerShell.")
    os.makedirs(outdir, exist_ok=True)
    facts = dj["facts"]
    pl, hook, scenes, signs, summary = arabic_script(es, facts)
    print(f"Format: {pl['format']}   Hook: {hook}")
    mood = es.get("music", {}).get("mood") or music.FORMAT_MOOD.get(pl["format"], "calm")      # same mood as the English reel
    song = music.pick(day, mood)
    pngs, durs = render_scenes(scenes, day, facts, hook, outdir)
    out = os.path.join(outdir, "reel.mp4")
    total = build_reel(pngs, durs, song["path"], song["start"], out)
    for p in pngs:
        os.remove(p)
    errs = qa_check(out)
    caption = build_caption(translate(hook), summary, song["credit"], pl, signs)
    with open(os.path.join(outdir, "reel_caption.txt"), "w", encoding="utf-8") as fh:
        fh.write(caption)
    with open(os.path.join(outdir, "reel_script.json"), "w", encoding="utf-8") as fh:
        json.dump({"plan": pl, "hook": hook, "scenes": scenes, "music": {k: song[k] for k in ("title", "start", "mood")},
                   "seconds": round(total, 1), "qa_errors": errs}, fh, indent=2, ensure_ascii=False)
    if errs:
        print("QA FAILED:", "; ".join(errs))
    else:
        h = [x for x in history() if x["day"] != day.isoformat()] + [{"day": day.isoformat(), "format": pl["format"], "hook": hook}]
        os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
        with open(HISTORY, "w", encoding="utf-8") as fh:
            json.dump(h[-120:], fh, indent=1, ensure_ascii=False)
        print(f"QA passed. {total:.1f}s, {os.path.getsize(out) / 1e6:.1f} MB -> {out}")
    return errs


if __name__ == "__main__":
    a = sys.argv[1:]
    d0 = next((x for x in a if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)), date.today().isoformat())
    dj = D.load_day(d0, a)                       # the ENGLISH readings JSON (facts only are used here)
    es, es_path = load_english_script(d0, a)
    print(f"English script: {es_path}")
    try:
        errs = make_reel(date.fromisoformat(d0), dj, es, os.path.join(HERE, "output", d0))
    except RuntimeError as e:
        sys.exit(str(e))
    sys.exit(1 if errs else 0)
