"""
reels.py - makes the daily Reel (1080 x 1920 MP4) from writer.py's output for a date.

    python reels.py 2026-12-01                    # make the Reel (needs output/readings_2026-12-01.json)
    python reels.py 2026-12-01 --format sign_spotlight     # force a format
    python reels.py 2026-12-01 --no-llm           # skip Qwen (uses built-in hooks)

Needs: ffmpeg on your PATH (Windows: winget install Gyan.FFmpeg), Pillow, numpy,
       designer.py, music.py, writer.py, astro.py in the same folder, and tracks.json + audio/.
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
from designer import ACCENT, GOLD, BODY, MUTED, GLYPH, DATES, TINT
import writer as Wr

HERE = os.path.dirname(os.path.abspath(__file__))
RW, RH = 1080, 1920
FPS, XFADE = 30, 0.5
HISTORY = os.path.join(HERE, "output", "reel_history.json")
ELEMENT_SIGNS = {e: [s for s in SIGNS if ELEMENT[s] == e] for e in ("fire", "earth", "air", "water")}
ROTATION = ["cosmic_weather", "moon_favorites", "love_forecast", "sign_spotlight",
            "share_this", "sign_spotlight", "cosmic_weather"]               # Mon..Sun
SIGN_FORMATS = {"moon_favorites", "love_forecast", "sign_spotlight", "share_this"}

DESCRIBE = {"Aries": "never waits for the green light", "Taurus": "will not skip dessert",
            "Gemini": "has 14 tabs and 3 conversations open", "Cancer": "remembers every birthday",
            "Leo": "walks in like it is a red carpet", "Virgo": "already color-coded the plan",
            "Libra": "still cannot pick a restaurant", "Scorpio": "knows everything and says nothing",
            "Sagittarius": "is always one flight away from somewhere", "Capricorn": "answers emails at 6 a.m.",
            "Aquarius": "has a theory about everything", "Pisces": "cries at commercials and means it"}
SEASON_VIBE = {"Aries": "bold starts and a lot of energy", "Taurus": "comfort, patience and slow pleasures",
               "Gemini": "curious chats and fast ideas", "Cancer": "home, family and soft feelings",
               "Leo": "confidence, fun and big hearts", "Virgo": "tidy plans and useful habits",
               "Libra": "balance, beauty and better talks", "Scorpio": "depth, honesty and intense focus",
               "Sagittarius": "big ideas and a hunger for adventure", "Capricorn": "goals, structure and steady climbing",
               "Aquarius": "original thinking and bright ideas", "Pisces": "dreams, empathy and creativity"}
SEASON_DO = {"fire": "Start the thing you keep postponing.", "earth": "Build one small, steady habit.",
             "air": "Reach out to someone new.", "water": "Slow down and trust your feelings."}
SEASON_AVOID = {"fire": "Avoid rushing other people.", "earth": "Avoid clinging to old routines.",
                "air": "Avoid overthinking every reply.", "water": "Avoid soaking up everyone's mood."}
RETRO_COPY = {"Mercury": ("Mercury turns retrograde, so slow down, double-check messages and revisit old plans.",
                          "Reread before you send.", "Avoid rushing big decisions."),
              "Venus": ("Venus turns retrograde, so old feelings may resurface and values need a second look.",
                        "Reflect on what you truly value.", "Avoid reopening old arguments."),
              "Mars": ("Mars turns retrograde, so energy runs slower and patience matters more.",
                       "Rest between tasks.", "Avoid rushing in while frustrated.")}
HOOK_FALLBACK = {
    "cosmic_weather": ["Here is what the sky is doing today", "Your cosmic weather report", "Read this before your day starts"],
    "moon_favorites": ["3 signs the Moon is spoiling today", "3 signs have the sky on their side", "3 signs get a gentle boost today"],
    "love_forecast": ["Your daily focus is here", "A little focus forecast for today", "What should you focus on today?"],
    "sign_spotlight": ["{sign}, this one is for you", "{sign}, read this slowly", "A quiet message for {sign}"],
    "share_this": ["Send this to the sign it describes", "Tag the sign that fits", "Which sign is your friend?"]}
HOOK_STYLE = {
    "cosmic_weather": "a calm, curious teaser about today's sky, addressed to the viewer",
    "moon_favorites": "a teaser about 3 signs the Moon favors today (do not name the signs)",
    "love_forecast": "a teaser about today's focus for 4 signs (do not name signs)",
    "sign_spotlight": "a personal call-out to one sign, naming it",
    "share_this": "a fun prompt to send the video to a friend of a certain sign (do not name signs)"}


# =============================================================== planner
def moon_change_line(f):
    m = f["placements"]["Moon"]
    nxt = SIGNS[(SIGNS.index(m["sign"]) + 1) % 12]
    return f"The Moon moves into {nxt} later today." if m["degree"] >= 15 else f"The Moon entered {m['sign']} earlier today."


def events_today(f):
    ev = []
    if f["sun_sign_changed"]:
        sun = f["placements"]["Sun"]
        new = SIGNS[(SIGNS.index(sun["sign"]) + 1) % 12] if sun["degree"] >= 15 else sun["sign"]
        ev.append({"type": "sun_ingress", "sign": new})
    if f["new_moon_today"]:
        ev.append({"type": "new_moon"})
    if f["full_moon_today"]:
        ev.append({"type": "full_moon"})
    order = ["Mercury", "Venus", "Mars"]
    for p in sorted(f["retro_started"], key=lambda x: order.index(x) if x in order else 9):
        ev.append({"type": "retro_started", "planet": p})
    for p in sorted(f["retro_ended"], key=lambda x: order.index(x) if x in order else 9):
        ev.append({"type": "retro_ended", "planet": p})
    return ev


def plan(day, facts, forced=None):
    ev = events_today(facts)
    fmt = forced or ("event_alert" if ev else ROTATION[day.weekday()])
    return {"format": fmt, "event": ev[0] if (ev and fmt == "event_alert") else None,
            "spotlight": SIGNS[(day.toordinal() * 5) % 12]}


# =============================================================== script (scenes)
def tip_of(day_json, element):
    for s in ELEMENT_SIGNS[element]:
        r = day_json["readings"].get(s)
        if r and not r.get("fallback"):
            return r["tip"]
    return day_json["readings"][ELEMENT_SIGNS[element][0]]["tip"]


def sentences(text):
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p for p in parts if p]


def build_scenes(pl, day, dj):
    f, R = dj["facts"], dj["readings"]
    rng = random.Random(day.toordinal())
    moon = f["placements"]["Moon"]["sign"]
    el = f["moon_element"]
    fmt = pl["format"]
    sc, signs, summary = [], [], ""
    if fmt == "cosmic_weather":
        mood = rng.choice(Wr.ELEMENT_MOOD[el])
        sc.append({"kind": "sky", "dur": 3.4})
        sc.append({"kind": "text", "label": "TODAY'S MOOD", "text": f"The Moon is in {moon}, so the day feels {mood}."})
        extra = None
        if f["moon_sign_changed"]:
            extra = ("LATER TODAY" if "later" in moon_change_line(f) else "EARLIER TODAY", moon_change_line(f))
        elif f["retrograde"] and any(p in Wr.RETRO_MEANING for p in f["retrograde"]):
            p = next(p for p in f["retrograde"] if p in Wr.RETRO_MEANING)
            extra = (f"{p.upper()} RETROGRADE", f"{p} is retrograde: {Wr.RETRO_MEANING[p]}.")
        elif f["aspects"]:
            extra = ("IN THE SKY", Wr.aspect_theme(f["aspects"][0]["text"]) + ".")
        if extra:
            sc.append({"kind": "text", "label": extra[0], "text": extra[1]})
        sc.append({"kind": "text", "label": "TRY THIS", "text": tip_of(dj, el)})
        summary = f"Moon in {moon} - {f['moon_phase']}"
    elif fmt == "moon_favorites":
        signs = ELEMENT_SIGNS[el]
        sc.append({"kind": "text", "label": "TODAY'S SKY", "text": f"The Moon is in {moon}, which favors the {el} signs today."})
        for s in signs:
            sc.append({"kind": "sign", "sign": s, "label": "FOR YOU", "text": R[s]["love"]})
        summary = f"The Moon favors the {el} signs today: {', '.join(signs)}."
    elif fmt == "love_forecast":
        signs = [ELEMENT_SIGNS[e][(day.toordinal() + i) % 3] for i, e in enumerate(("fire", "earth", "air", "water"))]
        for s in signs:
            sc.append({"kind": "sign", "sign": s, "label": "FOCUS", "text": R[s]["love"]})
        summary = "Today's focus: " + ", ".join(signs) + "."
    elif fmt == "sign_spotlight":
        s = pl["spotlight"]; signs = [s]
        sents = sentences(R[s]["reading"])
        sc.append({"kind": "sign", "sign": s, "label": "TODAY", "text": sents[0] if sents else R[s]["reading"]})
        if len(sents) > 1:
            sc.append({"kind": "text", "label": s.upper(), "text": " ".join(sents[1:]), "sign": s})
        sc.append({"kind": "text", "label": "SELF", "text": R[s]["love"], "sign": s})
        sc.append({"kind": "text", "label": "TIP", "text": R[s]["tip"], "sign": s})
        summary = f"{s}: your reading for today."
    elif fmt == "share_this":
        pool = SIGNS[:]; rng.shuffle(pool); signs = pool[:4]
        for s in signs:
            sc.append({"kind": "sign", "sign": s, "label": "SEND THIS TO", "text": f"The {s} who {DESCRIBE[s]}."})
        summary = "Send this to the sign it describes."
    elif fmt == "event_alert":
        e = pl["event"]
        if e["type"] == "sun_ingress":
            s = e["sign"]; ele = ELEMENT[s]
            title, meaning, do, avoid = f"{s.upper()} SEASON", f"The Sun moves into {s}: expect {SEASON_VIBE[s]}.", SEASON_DO[ele], SEASON_AVOID[ele]
        elif e["type"] == "new_moon":
            title, meaning, do, avoid = "NEW MOON", f"A fresh start in {moon}: a good time to set an intention.", "Write down one intention.", "Avoid comparing your start to anyone else's."
        elif e["type"] == "full_moon":
            title, meaning, do, avoid = "FULL MOON", f"Feelings run high and things come to light in {moon}.", "Let go of one thing you have outgrown.", "Avoid sending messages you may regret."
        elif e["type"] == "retro_started":
            p = e["planet"]; m, do, avoid = RETRO_COPY.get(p, (f"{p} turns retrograde, so {Wr.PLANET_THEME[p]} turns inward for a while.", "Review before you commit.", "Avoid forcing outcomes."))
            title, meaning = f"{p.upper()} RETROGRADE", m
        else:
            p = e["planet"]
            title, meaning, do, avoid = f"{p.upper()} TURNS DIRECT", f"{p} turns direct, so things that felt stuck start moving again.", "Restart the plan you paused.", "Avoid dwelling on what slowed you down."
        sc.append({"kind": "event", "title": title, "dur": 3.4})
        sc.append({"kind": "text", "label": "WHAT IT MEANS", "text": meaning})
        sc.append({"kind": "text", "label": "DO THIS", "text": do})
        sc.append({"kind": "text", "label": "AVOID", "text": avoid})
        summary = title.title() + ": what it means for you."
        pl["event_title"] = title
    sc.append({"kind": "cta", "dur": 2.8})
    for s in sc:
        if "dur" not in s:
            n = len(s["text"].split())
            s["dur"] = round(max(2.8, min(4.7, 1.5 + n * 0.27)), 2)
    return sc, signs, summary


# =============================================================== hook (the only LLM part)
def history():
    if os.path.exists(HISTORY):
        with open(HISTORY, encoding="utf-8-sig") as fh:
            return json.load(fh)
    return []


def event_hook(pl):
    e = pl["event"]
    t = e["type"]
    if t == "sun_ingress": return f"{e['sign']} season starts today"
    if t == "new_moon": return "New Moon today: set your intention"
    if t == "full_moon": return "Full Moon tonight: let it go"
    if t == "retro_started": return f"{e['planet']} turns retrograde today"
    return f"{e['planet']} turns direct today"


def valid_hook(h, pl, signs, recent_openings):
    n = len(Wr.words(h))
    if not 3 <= n <= 9 or len(h) > 70:
        return False
    if Wr.BANNED.search(h) or Wr.PROMISE.search(h) or Wr.EMOJI.search(h):
        return False
    others = [s for s in SIGNS if s not in signs] if pl["format"] == "sign_spotlight" else SIGNS
    if re.search(r"\b(" + "|".join(others) + r")\b", h, re.I):
        return False
    return Wr.opening(h) not in recent_openings


def write_hook(pl, day, facts, signs, use_llm=True):
    fmt = pl["format"]
    if fmt == "event_alert":
        return event_hook(pl)
    recent = {Wr.opening(h["hook"]) for h in history()[-30:]}
    rng = random.Random(day.toordinal() * 7)
    if use_llm:
        sign = pl["spotlight"]
        prompt = f"""Write ONE short hook (3 to 8 words) for the first second of an Instagram Reel.
Style: {HOOK_STYLE[fmt]}.{' The sign is ' + sign + '.' if fmt == 'sign_spotlight' else ''}
Voice: warm, curious, modern. Plain words. No emojis, no hashtags, no promises, no fear.
Moon today: {facts['moon_sign']} ({facts['moon_phase']}).
Good examples: "Read this before your day starts", "3 signs get good news today", "Your cosmic weather report".
Never begin with any of: {', '.join(sorted(recent)) or 'none'}.
Return JSON {{"hook": "..."}}."""
        for attempt in range(3):
            try:
                h = Wr.clean(Wr.ask_ollama(prompt, day.toordinal() + attempt, 0.8 + 0.1 * attempt, ) if False else _ask_hook(prompt, day.toordinal() + attempt, 0.8 + 0.1 * attempt)).strip().strip('"')
            except Exception as e:
                print(f"  hook attempt {attempt + 1} failed ({e.__class__.__name__}); using a built-in hook", file=sys.stderr)
                break
            if valid_hook(h, pl, signs, recent):
                return h
    options = [t.format(sign=pl["spotlight"]) for t in HOOK_FALLBACK[fmt]]
    fresh = [o for o in options if Wr.opening(o) not in recent] or options
    return rng.choice(fresh)


HOOK_SCHEMA = {"type": "object", "properties": {"hook": {"type": "string"}}, "required": ["hook"]}


def _ask_hook(prompt, seed, temp):
    import urllib.request
    body = json.dumps({"model": Wr.MODEL, "prompt": prompt, "format": HOOK_SCHEMA, "stream": False,
                       "options": {"temperature": temp, "seed": seed, "num_predict": 60}}).encode()
    req = urllib.request.Request(f"{Wr.OLLAMA_URL}/api/generate", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(json.loads(r.read())["response"]).get("hook", "")


# =============================================================== scene artist
def fit_block(text, font_fn, max_w, max_lines, start, minimum):
    size = start
    while True:
        f = font_fn(size)
        lines = D.wrap(text, f, max_w)
        if (len(lines) <= max_lines and max(f.getlength(w) for w in text.split()) <= max_w) or size <= minimum:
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


def render_scene(sc, idx, n, day, facts, hook):
    k = sc["kind"]
    t1, t2 = tints(sc, facts)
    img = D.background(day.toordinal(), n, idx, t1, t2, margins_only=k in ("hook", "sky", "event", "cta"))
    d = ImageDraw.Draw(img)
    cx = RW // 2
    accent = ACCENT[ELEMENT[sc["sign"]]] if sc.get("sign") else (200, 170, 255)

    if k == "hook":
        D.tracked(d, cx, 330, "DAILY HOROSCOPE", D.body(28, 600), GOLD, tracking=9, align="m")
        D.tracked(d, cx, 380, day.strftime("%A  /  %d %B").upper(), D.body(24, 500), MUTED, tracking=6, align="m")
        f, lines, size = fit_block(hook, D.head, 860, 4, 124, 70)
        lh = int(size * 1.22)
        y0 = 940 - (len(lines) - 1) * lh // 2
        for i, ln in enumerate(lines):
            D.glow_text(img, (cx, y0 + i * lh), ln, f, BODY, (150, 110, 255), radius=18, anchor="mm")
        ov = D.overlay(); od = ImageDraw.Draw(ov)
        od.line(((cx - 90) * 2, (y0 - lh) * 2, (cx + 90) * 2, (y0 - lh) * 2), fill=GOLD + (200,), width=4)
        od.line(((cx - 90) * 2, (y0 + len(lines) * lh - lh // 2 + 40) * 2, (cx + 90) * 2, (y0 + len(lines) * lh - lh // 2 + 40) * 2), fill=GOLD + (200,), width=4)
        D.merge(img, ov)
    elif k == "sky":
        D.tracked(d, cx, 330, "TODAY'S SKY", D.body(28, 600), GOLD, tracking=9, align="m")
        D.wheel(img, cx, 940, facts)
        d = ImageDraw.Draw(img)
        p = facts["placements"]
        D.tracked(d, cx, 940 - 56, "MOON IN", D.body(21, 600), MUTED, tracking=6, align="m")
        mf = D.fit_text(d, p["Moon"]["sign"].upper(), D.head, 340, 78, 40)
        D.glow_text(img, (cx, 940 + 22), p["Moon"]["sign"].upper(), mf, BODY, (150, 110, 255), radius=14)
        d.text((cx, 940 + 66), facts["moon_phase"], font=D.body(26, 500), fill=GOLD, anchor="mm")
        d.text((cx, 1420), f"Sun in {p['Sun']['sign']}   /   Moon in {p['Moon']['sign']}", font=D.body(27, 500), fill=BODY, anchor="mm")
    elif k == "text":
        f, lines, size = fit_block(sc["text"], lambda s: D.body(s, 600), 780, 7, 62, 40)
        lh = int(size * 1.4)
        box_h = len(lines) * lh + 200
        top = 960 - box_h // 2
        D.glass_card(img, (90, top, RW - 90, top + box_h), accent)
        d = ImageDraw.Draw(img)
        D.tracked(d, cx, top + 90, sc["label"], D.body(26, 700), accent, tracking=8, align="m")
        y = top + 150 + int(size * 0.9)
        for ln in lines:
            d.text((cx, y), ln, font=f, fill=BODY, anchor="ms"); y += lh
    elif k == "sign":
        s = sc["sign"]
        D.sign_glyph(img, cx, 560, s, 230)
        d = ImageDraw.Draw(img)
        nf = D.fit_text(d, s.upper(), D.head, 860, 124, 60)
        D.glow_text(img, (cx, 830), s.upper(), nf, GOLD, accent, radius=16)
        D.tracked(d, cx, 888, DATES[s].upper(), D.body(24, 600), MUTED, tracking=4, align="m")
        f, lines, size = fit_block(sc["text"], lambda z: D.body(z, 600), 780, 5, 56, 38)
        lh = int(size * 1.4)
        box_h = len(lines) * lh + 200
        top = 990
        D.glass_card(img, (90, top, RW - 90, top + box_h), accent)
        d = ImageDraw.Draw(img)
        D.tracked(d, cx, top + 90, sc["label"], D.body(26, 700), accent, tracking=8, align="m")
        y = top + 150 + int(size * 0.9)
        for ln in lines:
            d.text((cx, y), ln, font=f, fill=BODY, anchor="ms"); y += lh
    elif k == "event":
        D.tracked(d, cx, 600, "ASTRO ALERT", D.body(30, 700), GOLD, tracking=10, align="m")
        f, lines, size = fit_block(sc["title"], D.head, 860, 3, 118, 60)
        lh = int(size * 1.2)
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
        D.glow_text(img, (cx, 665), "?", D.head(190), GOLD, (190, 130, 255), radius=22, anchor="mm")
        D.glow_text(img, (cx, 1000), "WHAT'S YOUR", D.head(80), BODY, (150, 110, 255), radius=16)
        D.glow_text(img, (cx, 1100), "SIGN?", D.head(112), GOLD, (150, 110, 255), radius=18)
        d = ImageDraw.Draw(img)
        d.text((cx, 1200), "Comment it below for", font=D.body(36, 500), fill=BODY, anchor="mm")
        d.text((cx, 1252), "your personal reading", font=D.body(36, 500), fill=BODY, anchor="mm")
        labels = ["SAVE", "SHARE", "FOLLOW"]
        f = D.body(26, 700)
        widths = [sum(f.getlength(c) for c in t) + 5 * (len(t) - 1) + 64 for t in labels]
        gap = 22; x = cx - (sum(widths) + gap * 2) / 2
        ov = D.overlay(); od = ImageDraw.Draw(ov); x0 = x
        for t, w in zip(labels, widths):
            od.rounded_rectangle((x * 2, 1330 * 2, (x + w) * 2, 1390 * 2), 60, fill=GOLD + (36,), outline=GOLD + (200,), width=3)
            x += w + gap
        D.merge(img, ov)
        d = ImageDraw.Draw(img); x = x0
        for t, w in zip(labels, widths):
            D.tracked(d, x + w / 2, 1368, t, f, GOLD, tracking=5, align="m"); x += w + gap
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
    tags = ["#horoscope", "#dailyhoroscope", "#astrology", "#zodiac", "#reels"]
    tags += [f"#{s.lower()}" for s in signs[:2]]
    if pl["format"] == "event_alert":
        tags.append("#astrologyalert")
    return " ".join(tags[:8])


def build_caption(hook, summary, credit, pl, signs):
    cta = ["Comment your sign for a personal reading \U0001F4AC", "Which sign are you? Tell me below \u2728"][len(hook) % 2]
    return (f"{hook}\n\n{summary}\n\n{cta}\nSave this for later and send it to a friend who needs it.\n\n"
            f"For entertainment only.\n\n{credit}\n\n{hashtags(pl, signs)}")


def make_reel(day, dj, outdir, forced=None, use_llm=True):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.exit("ffmpeg was not found. Install it (PowerShell: winget install Gyan.FFmpeg), then reopen PowerShell.")
    os.makedirs(outdir, exist_ok=True)
    facts = dj["facts"]
    pl = plan(day, facts, forced)
    scenes, signs, summary = build_scenes(pl, day, dj)
    hook = write_hook(pl, day, facts, signs, use_llm)
    print(f"Format: {pl['format']}   Hook: {hook}")
    mood = music.FORMAT_MOOD.get("event_alert" if pl["format"] == "event_alert" else pl["format"], "calm")
    song = music.pick(day, mood)
    pngs, durs = render_scenes(scenes, day, facts, hook, outdir)
    out = os.path.join(outdir, "reel.mp4")
    total = build_reel(pngs, durs, song["path"], song["start"], out)
    for p in pngs:
        os.remove(p)
    errs = qa_check(out)
    caption = build_caption(hook, summary, song["credit"], pl, signs)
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
    forced = a[a.index("--format") + 1] if "--format" in a else None
    src = os.path.join(HERE, "output", f"readings_{d0}.json")
    if not os.path.exists(src):
        sys.exit(f"Missing {src}\nRun first:  python writer.py {d0}")
    with open(src, encoding="utf-8-sig") as fh:
        dj = json.load(fh)
    sys.exit(1 if make_reel(date.fromisoformat(d0), dj, os.path.join(HERE, "output", d0), forced, "--no-llm" not in a) else 0)