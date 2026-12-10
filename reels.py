"""
reels.py (ARABIC) - makes the daily Arabic Reel (1080 x 1920 MP4) from the ENGLISH readings JSON.

It follows exactly the same plan as the English reels.py (same weekday rotation, same event alerts,
same signs), but every on-screen text, hook and caption is in Arabic. English source sentences are
translated by designer.translate() (local Ollama, cached in output/translations_ar.json).

    python reels.py 2026-12-01                    # needs output/readings_2026-12-01.json (the English one)
    python reels.py 2026-12-01 --src ../english/output/readings_2026-12-01.json
    python reels.py 2026-12-01 --format sign_spotlight
    python reels.py 2026-12-01 --no-llm           # built-in Arabic hooks (translation still uses the cache / Ollama)

Needs: ffmpeg on your PATH, Pillow, numpy, arabic-reshaper, python-bidi,
       designer.py (the Arabic one), music.py, writer.py, astro.py in the same folder, tracks.json + audio/.
"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from PIL import ImageDraw

import designer as D
import music
from astro import SIGNS, ELEMENT
from designer import (ACCENT, GOLD, BODY, MUTED, TINT, AR_SIGNS, AR_DATES, AR_ELEMENTS_PL,
                      ar, has_ar, translate, end_sentence, planet_ar, weekday_ar, month_ar, moon_phase_ar)
import writer as Wr

HERE = os.path.dirname(os.path.abspath(__file__))
RW, RH = 1080, 1920
FPS, XFADE = 30, 0.5
HISTORY = os.path.join(HERE, "output", "reel_history.json")
ELEMENT_SIGNS = {e: [s for s in SIGNS if ELEMENT[s] == e] for e in ("fire", "earth", "air", "water")}
FORMATS = {"cosmic_weather", "moon_favorites", "love_forecast", "sign_spotlight", "share_this", "event_alert"}
ROTATION = ["cosmic_weather", "moon_favorites", "love_forecast", "sign_spotlight",
            "share_this", "sign_spotlight", "cosmic_weather"]               # Mon..Sun (same as English)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2728]")

# ----------------------------------------------------------------- Arabic copy
DESCRIBE_AR = {"Aries": "لا ينتظر الإشارة الخضراء أبداً", "Taurus": "لن يتنازل عن الحلوى",
               "Gemini": "لديه 14 تبويباً و3 محادثات مفتوحة", "Cancer": "يتذكر كل أعياد الميلاد",
               "Leo": "يدخل وكأنه على السجادة الحمراء", "Virgo": "رتّب الخطة بالألوان مسبقاً",
               "Libra": "ما زال لا يستطيع اختيار مطعم", "Scorpio": "يعرف كل شيء ولا يقول شيئاً",
               "Sagittarius": "دائماً على بعد رحلة واحدة من مكان ما", "Capricorn": "يرد على الرسائل في السادسة صباحاً",
               "Aquarius": "لديه نظرية في كل شيء", "Pisces": "يبكي في الإعلانات ويعني ذلك"}
SEASON_VIBE_AR = {"Aries": "بدايات جريئة وطاقة عالية", "Taurus": "راحة وصبر ومتع هادئة",
                  "Gemini": "أحاديث فضولية وأفكار سريعة", "Cancer": "البيت والعائلة والمشاعر الدافئة",
                  "Leo": "ثقة ومرح وقلوب كبيرة", "Virgo": "خطط مرتبة وعادات مفيدة",
                  "Libra": "توازن وجمال وحوارات أفضل", "Scorpio": "عمق وصدق وتركيز شديد",
                  "Sagittarius": "أفكار كبيرة وشغف بالمغامرة", "Capricorn": "أهداف وتنظيم وصعود ثابت",
                  "Aquarius": "تفكير مبتكر وأفكار لامعة", "Pisces": "أحلام وتعاطف وإبداع"}
SEASON_DO_AR = {"fire": "ابدأ الأمر الذي ما زلت تؤجله.", "earth": "ابنِ عادة صغيرة وثابتة.",
                "air": "تواصل مع شخص جديد.", "water": "أبطئ وثق بمشاعرك."}
SEASON_AVOID_AR = {"fire": "تجنب استعجال الآخرين.", "earth": "تجنب التمسك بالروتين القديم.",
                   "air": "تجنب الإفراط في التفكير بكل رد.", "water": "تجنب امتصاص مزاج الجميع."}
RETRO_COPY_AR = {"Mercury": ("يبدأ عطارد تراجعه، فأبطئ وراجع رسائلك وعد إلى الخطط القديمة.",
                             "أعد القراءة قبل الإرسال.", "تجنب استعجال القرارات الكبيرة."),
                 "Venus": ("تبدأ الزهرة تراجعها، فقد تعود مشاعر قديمة وتحتاج قيمك إلى نظرة ثانية.",
                           "تأمل فيما تقدّره حقاً.", "تجنب فتح الخلافات القديمة."),
                 "Mars": ("يبدأ المريخ تراجعه، فتبطؤ الطاقة ويصبح الصبر أهم.",
                          "ارتح بين المهام.", "تجنب الاندفاع وأنت غاضب.")}
HOOK_FALLBACK = {
    "cosmic_weather": ["إليك ما تفعله السماء اليوم", "تقرير طقسك الفلكي", "اقرأ هذا قبل أن يبدأ يومك"],
    "moon_favorites": ["3 أبراج يدللها القمر اليوم", "3 أبراج والسماء في صفها", "3 أبراج تحصل على دفعة لطيفة اليوم"],
    "love_forecast": ["وصل ما يستحق تركيزك اليوم", "توقع صغير لما يستحق تركيزك", "على ماذا تركّز اليوم؟"],
    "sign_spotlight": ["{sign}، هذه الرسالة لك", "{sign}، اقرأ هذا ببطء", "رسالة هادئة لبرج {sign}"],
    "share_this": ["أرسل هذا للبرج الذي يشبهه", "اذكر البرج الذي يناسبه", "أي برج هو صديقك؟"]}
HOOK_STYLE = {
    "cosmic_weather": "a calm, curious teaser about today's sky, addressed to the viewer",
    "moon_favorites": "a teaser about 3 signs the Moon favors today (do not name the signs)",
    "love_forecast": "a teaser about today's focus for 4 signs (do not name signs)",
    "sign_spotlight": "a personal call-out to one sign, naming it",
    "share_this": "a fun prompt to send the video to a friend of a certain sign (do not name signs)"}


# =============================================================== planner (same logic as English)
def moon_change_line(f):
    m = f["placements"]["Moon"]
    nxt = SIGNS[(SIGNS.index(m["sign"]) + 1) % 12]
    if m["degree"] >= 15:
        return "later", f"ينتقل القمر إلى برج {AR_SIGNS[nxt]} لاحقاً اليوم."
    return "earlier", f"دخل القمر برج {AR_SIGNS[m['sign']]} في وقت سابق اليوم."


def events_today(f):
    ev = []
    if f.get("sun_sign_changed"):
        sun = f["placements"]["Sun"]
        new = SIGNS[(SIGNS.index(sun["sign"]) + 1) % 12] if sun["degree"] >= 15 else sun["sign"]
        ev.append({"type": "sun_ingress", "sign": new})
    if f.get("new_moon_today"):
        ev.append({"type": "new_moon"})
    if f.get("full_moon_today"):
        ev.append({"type": "full_moon"})
    order = ["Mercury", "Venus", "Mars"]
    for p in sorted(f.get("retro_started") or [], key=lambda x: order.index(x) if x in order else 9):
        ev.append({"type": "retro_started", "planet": p})
    for p in sorted(f.get("retro_ended") or [], key=lambda x: order.index(x) if x in order else 9):
        ev.append({"type": "retro_ended", "planet": p})
    return ev


def plan(day, facts, forced=None):
    ev = events_today(facts)
    if forced and forced not in FORMATS:
        raise RuntimeError(f"Unknown --format '{forced}'. Choose one of: {', '.join(sorted(FORMATS))}")
    if forced == "event_alert" and not ev:
        raise RuntimeError("--format event_alert needs an astrological event today (ingress, new/full Moon, retrograde) and there is none.")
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
    parts = re.split(r"(?<=[.!?؟])\s+", text.strip())
    return [p for p in parts if p]


def build_scenes(pl, day, dj):
    """Same structure as the English reel; texts are Arabic. Only the texts actually used get translated."""
    f, R = dj["facts"], dj["readings"]
    rng = random.Random(day.toordinal())                 # same seed + same calls as English = same choices
    moon = f["placements"]["Moon"]["sign"]
    moon_ar = AR_SIGNS[moon]
    el = f.get("moon_element") or ELEMENT[moon]
    fmt = pl["format"]
    sc, signs, summary = [], [], ""
    if fmt == "cosmic_weather":
        mood = rng.choice(Wr.ELEMENT_MOOD[el])
        sc.append({"kind": "sky", "dur": 3.4})
        sc.append({"kind": "text", "label": "أجواء اليوم",
                   "text": f"القمر في برج {moon_ar}، وأجواء اليوم: {translate(mood).rstrip('. ')}."})
        extra = None
        if f.get("moon_sign_changed"):
            when, line = moon_change_line(f)
            extra = ("لاحقاً اليوم" if when == "later" else "في وقت سابق اليوم", line)
        elif any(p in Wr.RETRO_MEANING for p in f.get("retrograde") or []):
            p = next(p for p in f["retrograde"] if p in Wr.RETRO_MEANING)
            extra = (f"تراجع {planet_ar(p)}", f"{planet_ar(p)} متراجع: {end_sentence(translate(Wr.RETRO_MEANING[p]))}")
        elif f.get("aspects"):
            extra = ("في السماء", end_sentence(translate(Wr.aspect_theme(f["aspects"][0]["text"]))))
        if extra:
            sc.append({"kind": "text", "label": extra[0], "text": extra[1]})
        sc.append({"kind": "text", "label": "جرّب هذا", "text": translate(tip_of(dj, el))})
        summary = f"القمر في برج {moon_ar} - {moon_phase_ar(f['moon_phase'])}"
    elif fmt == "moon_favorites":
        signs = ELEMENT_SIGNS[el]
        sc.append({"kind": "text", "label": "سماء اليوم",
                   "text": f"القمر في برج {moon_ar}، وهذا يصب في صالح الأبراج {AR_ELEMENTS_PL[el]} اليوم."})
        for s in signs:
            sc.append({"kind": "sign", "sign": s, "label": "لأجلك", "text": translate(R[s]["love"])})
        summary = f"القمر يدلل الأبراج {AR_ELEMENTS_PL[el]} اليوم: " + "، ".join(AR_SIGNS[s] for s in signs) + "."
    elif fmt == "love_forecast":
        signs = [ELEMENT_SIGNS[e][(day.toordinal() + i) % 3] for i, e in enumerate(("fire", "earth", "air", "water"))]
        for s in signs:
            sc.append({"kind": "sign", "sign": s, "label": "تركيزك اليوم", "text": translate(R[s]["love"])})
        summary = "تركيز اليوم: " + "، ".join(AR_SIGNS[s] for s in signs) + "."
    elif fmt == "sign_spotlight":
        s = pl["spotlight"]; signs = [s]
        reading_ar = translate(R[s]["reading"])
        sents = sentences(reading_ar)
        sc.append({"kind": "sign", "sign": s, "label": "اليوم", "text": sents[0] if sents else reading_ar})
        if len(sents) > 1:
            sc.append({"kind": "text", "label": AR_SIGNS[s], "text": " ".join(sents[1:]), "sign": s})
        sc.append({"kind": "text", "label": D.LOVE_LABEL, "text": translate(R[s]["love"]), "sign": s})
        sc.append({"kind": "text", "label": D.TIP_LABEL, "text": translate(R[s]["tip"]), "sign": s})
        summary = f"برج {AR_SIGNS[s]}: قراءتك لهذا اليوم."
    elif fmt == "share_this":
        pool = SIGNS[:]; rng.shuffle(pool); signs = pool[:4]
        for s in signs:
            sc.append({"kind": "sign", "sign": s, "label": "أرسل هذا إلى",
                       "text": f"برج {AR_SIGNS[s]} الذي {DESCRIBE_AR[s]}."})
        summary = "أرسل هذا إلى البرج الذي يشبهه."
    elif fmt == "event_alert":
        e = pl["event"]
        if e["type"] == "sun_ingress":
            s = e["sign"]; ele = ELEMENT[s]
            title = f"موسم {AR_SIGNS[s]}"
            meaning = f"تنتقل الشمس إلى برج {AR_SIGNS[s]}: توقع {SEASON_VIBE_AR[s]}."
            do, avoid = SEASON_DO_AR[ele], SEASON_AVOID_AR[ele]
        elif e["type"] == "new_moon":
            title, meaning = "قمر جديد", f"بداية جديدة في برج {moon_ar}: وقت مناسب لتحديد نية."
            do, avoid = "اكتب نية واحدة.", "تجنب مقارنة بدايتك ببداية غيرك."
        elif e["type"] == "full_moon":
            title, meaning = "بدر كامل", f"المشاعر مرتفعة والأمور تنكشف في برج {moon_ar}."
            do, avoid = "تخلَّ عن أمر واحد تجاوزته.", "تجنب إرسال رسائل قد تندم عليها."
        elif e["type"] == "retro_started":
            p = e["planet"]; pa = planet_ar(p)
            m, do, avoid = RETRO_COPY_AR.get(p, (f"يبدأ {pa} تراجعه، فتتجه طاقته نحو الداخل لفترة.",
                                                 "راجع الأمور قبل الالتزام.", "تجنب فرض النتائج."))
            title, meaning = f"تراجع {pa}", m
        else:
            pa = planet_ar(e["planet"])
            title, meaning = f"{pa} يعود إلى المسار المباشر", f"يعود {pa} إلى المسار المباشر، فتبدأ الأمور العالقة بالتحرك من جديد."
            do, avoid = "استأنف الخطة التي أوقفتها.", "تجنب التوقف عند ما أبطأك."
        sc.append({"kind": "event", "title": title, "dur": 3.4})
        sc.append({"kind": "text", "label": "ماذا يعني ذلك", "text": meaning})
        sc.append({"kind": "text", "label": "افعل هذا", "text": do})
        sc.append({"kind": "text", "label": "تجنب", "text": avoid})
        summary = f"{title}: ماذا يعني لك."
        pl["event_title"] = title
    sc.append({"kind": "cta", "dur": 2.8})
    for s in sc:
        if "dur" not in s:
            n = len(s["text"].split())
            s["dur"] = round(max(2.8, min(5.0, 1.6 + n * 0.30)), 2)      # Arabic is read a little slower
    return sc, signs, summary


# =============================================================== hook (the only LLM part)
def history():
    if os.path.exists(HISTORY):
        try:
            with open(HISTORY, encoding="utf-8-sig") as fh:
                data = json.load(fh)
            return [x for x in data if isinstance(x, dict) and "day" in x and "hook" in x]
        except (OSError, ValueError):
            print("  Warning: reel_history.json is unreadable; ignoring it.", file=sys.stderr)
    return []


def opening(h):
    return " ".join(str(h).split()[:2])


def event_hook(pl):
    e = pl["event"]
    t = e["type"]
    if t == "sun_ingress": return f"يبدأ موسم {AR_SIGNS[e['sign']]} اليوم"
    if t == "new_moon": return "قمر جديد اليوم: حدد نيتك"
    if t == "full_moon": return "بدر الليلة: دعه يرحل"
    if t == "retro_started": return f"{planet_ar(e['planet'])} يبدأ تراجعه اليوم"
    return f"{planet_ar(e['planet'])} يعود إلى المسار المباشر اليوم"


def valid_hook(h, pl, signs, recent_openings):
    n = len(h.split())
    if not 2 <= n <= 9 or len(h) > 60 or not has_ar(h) or EMOJI.search(h) or re.search(r"[A-Za-z]", h):
        return False
    if D._foreign_letters(h):          # ANY non-Arabic letter: Latin (even glued to a word), Chinese, Cyrillic...
        return False
    others = [AR_SIGNS[s] for s in SIGNS if s not in signs] if pl["format"] == "sign_spotlight" else list(AR_SIGNS.values())
    if any(o in h for o in others):
        return False
    return opening(h) not in recent_openings


def write_hook(pl, day, facts, signs, use_llm=True):
    fmt = pl["format"]
    if fmt == "event_alert":
        return event_hook(pl)
    recent = {opening(h["hook"]) for h in history()[-30:] if h["day"] != day.isoformat()}   # re-running a day may reuse its own hook
    rng = random.Random(day.toordinal() * 7)
    sign_ar = AR_SIGNS[pl["spotlight"]]
    if use_llm:
        prompt = f"""Write ONE short hook (2 to 7 words) in Modern Standard Arabic for the first second of an Instagram Reel.
Style: {HOOK_STYLE[fmt]}.{' The sign is ' + sign_ar + '.' if fmt == 'sign_spotlight' else ''}
Voice: warm, curious, modern. Plain words. No emojis, no hashtags, no promises, no fear, no English words.
Moon today: {AR_SIGNS[facts['placements']['Moon']['sign']]} ({moon_phase_ar(facts['moon_phase'])}).
Good examples: "اقرأ هذا قبل أن يبدأ يومك", "3 أبراج تحصل على أخبار جيدة اليوم", "تقرير طقسك الفلكي".
Never begin with any of: {', '.join(sorted(recent)) or 'none'}.
Return JSON {{"hook": "..."}}."""
        schema = {"type": "object", "properties": {"hook": {"type": "string"}}, "required": ["hook"]}
        num_predict = 120
        for attempt in range(3):
            try:
                raw, truncated = D._ollama_generate(prompt, day.toordinal() + attempt, 0.8 + 0.1 * attempt,
                                                    field="hook", schema=schema, num_predict=num_predict)
            except Exception as e:
                print(f"  hook attempt {attempt + 1} failed ({e.__class__.__name__}); using a built-in hook", file=sys.stderr)
                break
            if truncated:                                  # cut off mid-JSON: retry with more room
                num_predict *= 2
                continue
            h = D._clean_ar(raw)
            if valid_hook(h, pl, signs, recent):
                return h
    options = [t.format(sign=sign_ar) for t in HOOK_FALLBACK[fmt]]
    fresh = [o for o in options if opening(o) not in recent] or options
    return rng.choice(fresh)


# =============================================================== scene artist
def fit_block(text, font_fn, max_w, max_lines, start, minimum):
    size = start
    while True:
        f = font_fn(size)
        lines = D.wrap(text, f, max_w)
        ok = len(lines) <= max_lines and D.longest_word(text, f) <= max_w
        if ok or size <= minimum:
            if not ok:
                print(f"  WARNING: text does not fit ({len(lines)} lines at {size}px): {text[:40]}...", flush=True)
            return f, lines, size
        size -= 2


def tints(sc, facts):
    if sc["kind"] in ("sign",) or sc.get("sign"):
        t = TINT[ELEMENT[sc["sign"]]]
        return t, t
    if sc["kind"] == "sky":
        return TINT[facts.get("moon_element") or ELEMENT[facts["placements"]["Moon"]["sign"]]], (96, 60, 190)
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
        try:
            for i, sc in enumerate(allsc):
                im = render_scene(sc, i, len(allsc), day, facts, hook).convert("RGB")
                p = os.path.join(outdir, f"_scene{i}.png")
                paths.append(p)
                im.save(p, compress_level=1)               # ffmpeg re-encodes these anyway: small+slow PNGs are wasted time
                if i == 0:
                    im.save(os.path.join(outdir, "reel_cover.jpg"), "JPEG", quality=92)
        except BaseException:
            _remove(paths)
            raise
        return paths, [s["dur"] for s in allsc]
    finally:
        D.H = old


# =============================================================== editor (ffmpeg)
def _remove(paths):
    for p in paths:
        try:
            os.remove(p)
        except OSError:
            pass


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg failed: " + r.stderr[-600:])
    return r


def build_reel(pngs, durs, music_path, music_start, out, music_vol=0.5):
    tmp = os.path.dirname(out)
    clips = [os.path.join(tmp, f"_clip{i}.mp4") for i in range(len(pngs))]

    def encode(i):
        frames = int((durs[i] + XFADE) * FPS)
        vf = (f"scale=2160:-1,zoompan=z='min(zoom+0.0004,1.08)':d={frames}"
              f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={RW}x{RH}:fps={FPS},format=yuv420p")
        run(["ffmpeg", "-y", "-i", pngs[i], "-vf", vf, "-frames:v", str(frames),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", clips[i]])

    try:
        with ThreadPoolExecutor(max_workers=max(1, min(4, os.cpu_count() or 1))) as ex:
            list(ex.map(encode, range(len(clips))))            # clips are independent: encode them side by side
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
        return total
    finally:
        _remove(clips)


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


def assert_pure_arabic(hook, scenes):
    """Last line of defence: nothing drawn on screen may contain a non-Arabic letter (Latin, Chinese, Cyrillic...)."""
    shown = [("hook", hook)]
    for i, sc in enumerate(scenes):
        shown += [(f"scene {i} {k}", sc[k]) for k in ("label", "text", "title") if isinstance(sc.get(k), str)]
    bad = [(where, "".join(dict.fromkeys(D._foreign_letters(t))), t) for where, t in shown if D._foreign_letters(t)]
    if bad:
        raise RuntimeError("Non-Arabic letters in on-screen text, nothing was rendered:\n" +
                           "\n".join(f"  {w}: {chars!r} in {t[:60]!r}" for w, chars, t in bad) +
                           "\nRe-run with --refresh-translations to regenerate the cached translations.")


def make_reel(day, dj, outdir, forced=None, use_llm=True):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        sys.exit("ffmpeg was not found. Install it (PowerShell: winget install Gyan.FFmpeg), then reopen PowerShell.")
    os.makedirs(outdir, exist_ok=True)
    facts = dj["facts"]
    pl = plan(day, facts, forced)
    scenes, signs, summary = build_scenes(pl, day, dj)
    hook = write_hook(pl, day, facts, signs, use_llm)
    assert_pure_arabic(hook, scenes)
    print(f"Format: {pl['format']}   Hook: {hook}")
    mood = music.FORMAT_MOOD.get("event_alert" if pl["format"] == "event_alert" else pl["format"], "calm")
    song = music.pick(day, mood)
    pngs, durs = render_scenes(scenes, day, facts, hook, outdir)
    out = os.path.join(outdir, "reel.mp4")
    try:
        total = build_reel(pngs, durs, song["path"], song["start"], out)
    finally:
        _remove(pngs)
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
    try:                                    # Arabic in print() must not crash a redirected / cp1252 console
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass
    a = sys.argv[1:]
    d0 = next((x for x in a if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)), date.today().isoformat())
    forced = None
    if "--format" in a:
        i = a.index("--format")
        if i + 1 >= len(a):
            sys.exit("--format needs a value: " + ", ".join(sorted(FORMATS)))
        forced = a[i + 1]
    dj = D.load_day(d0, a)
    try:
        errs = make_reel(date.fromisoformat(d0), dj, os.path.join(HERE, "output", d0), forced, "--no-llm" not in a)
    except RuntimeError as e:
        sys.exit(str(e))
    sys.exit(1 if errs else 0)
