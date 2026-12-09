"""
writer.py - turns astro.py facts into 12 short daily readings with your local Qwen (Ollama).
"""
import json
import os
import re
import sqlite3
import sys
import time
import urllib.request
import zlib
from datetime import date
from collections import Counter

from astro import SIGNS, ELEMENT, day_facts


def translate_to_arabic(text):
    if not text or not isinstance(text, str):
        return text
    try:
        url = f"https://api.mymemory.translated.net/get?q={urllib.parse.quote(text)}&langpair=en|ar"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            res = json.loads(r.read())
            translated = res.get("responseData", {}).get("translatedText", "")
            return translated if translated else text
    except Exception:
        return text

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")
VOICE = ("authoritative yet accessible, deeply insightful, and grounded in traditional astrology. "
         "Write with the precision of an astronomer and the intuition of a master astrologer.")
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "history.db")
MAX_ATTEMPTS = 4
MAX_FALLBACK_RETRIES = 3  # How many times to completely restart a failed sign
SOFT_ERRORS = {"opening already used by another sign today",
               "too similar to another sign's text today"}   
SOFT_ERROR = "opening already used by another sign today"

RULER = {"Aries": "Mars", "Taurus": "Venus", "Gemini": "Mercury", "Cancer": "Moon",
         "Leo": "Sun", "Virgo": "Mercury", "Libra": "Venus", "Scorpio": "Pluto",
         "Sagittarius": "Jupiter", "Capricorn": "Saturn", "Aquarius": "Uranus",
         "Pisces": "Neptune"}

SCHEMA = {"type": "object",
          "properties": {"reading": {"type": "string"},
                         "love": {"type": "string"},
                         "tip": {"type": "string"}},
          "required": ["reading", "love", "tip"]}

LIMITS = {"reading": (12, 35), "love": (5, 15), "tip": (4, 14)} 

BANNED = re.compile(
    r"\b(death|die|dies|dying|dead|suicide|kill\w*|cancer|illness|disease|sick|"
    r"diagnos\w*|medication|doctor|pregnan\w*|invest\w*|stocks?|crypto\w*|lottery|"
    r"gambl\w*|bankrupt\w*|lawsuit|divorce|funeral|accident|guarantee\w*|"
    r"as an ai|language model|trine|sextile|conjunct\w*|quincunx|opposition|orb)\b", re.I)
PROMISE = re.compile(r"\b(will|won't|going to|definitely|certainly|surely|for sure|"
                     r"you'll|they'll|everyone|everybody)\b", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF#{}\\[\\]]")


PLANET_THEME = {"Sun": "vitality and ego", "Moon": "emotions and instinct", "Mercury": "communication and logic",
                "Venus": "love and values", "Mars": "drive and action", "Jupiter": "expansion and optimism",
                "Saturn": "discipline and structure", "Uranus": "innovation and disruption",
                "Neptune": "intuition and dreams", "Pluto": "transformation and power"}
ASPECT_PHRASE = {"trine": "a harmonious flow", "sextile": "supportive opportunities",
                 "conjunct": "a fusion of energy", "square": "dynamic tension",
                 "opposite": "a call for balance"}
ELEMENT_MOOD = {"fire": ["passionate and energetic", "bold and spirited", "warm and dynamic"],
                "earth": ["practical and grounded", "steady and productive", "calm and tangible"],
                "air": ["intellectual and curious", "social and communicative", "innovative and quick"],
                "water": ["emotional and intuitive", "deep and reflective", "empathic and fluid"]}
LOVE_AUDIENCES = ["a partner", "a close family member", "a trusted friend", "your own inner self",
                  "a colleague or peer", "a new acquaintance"]
TIP_STYLES = ["physical grounding", "domestic organization", "mental reflection",
              "sensory engagement", "outdoor connection", "intellectual pursuit"]

FOCUS_AREAS = ["career and ambition", "romance and partnership", "social networks and community", 
               "creative expression", "rest and spiritual wellness", "home and private life", 
               "education and philosophy", "travel and expansion"]
TRAITS = {"Aries": "pioneering, direct, and courageous", "Taurus": "grounded, sensual, and steadfast",
          "Gemini": "curious, adaptable, and communicative", "Cancer": "nurturing, protective, and deeply intuitive",
          "Leo": "regal, expressive, and magnanimous", "Virgo": "analytical, helpful, and precise",
          "Libra": "diplomatic, aesthetic, and relationship-oriented", "Scorpio": "intense, strategic, and transformative",
          "Sagittarius": "philosophical, adventurous, and candid", "Capricorn": "ambitious, disciplined, and pragmatic",
          "Aquarius": "independent, visionary, and unconventional", "Pisces": "imaginative, compassionate, and artistic"}
RETRO_MEANING = {"Mercury": "re-evaluating communication and logistics",
                 "Venus": "reviewing relationships and core values",
                 "Mars": "pacing physical energy and reassessing action"}


def aspect_theme(text):
    a, kind, b = text.split(" ")
    return f"{PLANET_THEME[a].capitalize()} forms {ASPECT_PHRASE[kind]} with {PLANET_THEME[b]}"


def themes_for(sign, facts):
    t = []
    if "personal" in facts and sign in facts["personal"]:
        for planet, h, text in facts["personal"][sign]:
            t.append(text)

    moon_el = facts["moon_element"]
    
    if facts["moon_sign"] == sign:
        t.append("The Moon is currently transiting your own sign, amplifying your emotional instincts and bringing your true feelings to the surface.")
    elif moon_el == ELEMENT[sign]:
        t.append(f"The Moon is transiting a fellow {moon_el} sign, which naturally harmonizes with your elemental nature and brings emotional ease.")

    ruler = RULER[sign]
    if ruler in facts["retrograde"]:
        t.append(f"{ruler}, your ruling planet, is retrograde. This cosmic phase asks you to slow down and engage in {RETRO_MEANING.get(ruler, 'internal review')}.")

    for a in facts["aspects"][:2]:
        t.append(aspect_theme(a["text"]))
        
    if t:
        idx = SIGNS.index(sign) % len(t)
        t = t[idx:] + t[:idx]
        
    return t[:4]


def focus_area(sign, facts):
    day_no = date.fromisoformat(facts["date"]).toordinal()
    return FOCUS_AREAS[(day_no + SIGNS.index(sign)) % len(FOCUS_AREAS)]


def sign_facts(sign, facts):
    n = date.fromisoformat(facts["date"]).toordinal() + SIGNS.index(sign)
    return {"sign": sign, "element": ELEMENT[sign], "nature": TRAITS[sign],
            "ruler": RULER[sign],
            "focus_area_today": focus_area(sign, facts),
            "love_audience": LOVE_AUDIENCES[n % len(LOVE_AUDIENCES)],
            "tip_style": TIP_STYLES[(n * 5 + 1) % len(TIP_STYLES)],
            "themes": themes_for(sign, facts)}


EXAMPLES = [
    ("Mercury's sharp alignment sharpens your natural wit today, allowing you to articulate complex ideas with effortless precision.",
     "Practice patience when conversations get heated.", "Journal your most profound thoughts this evening."),
    ("A harmonious flow between your ruling planet and the Sun brings a surge of vitality. Use this grounded energy to tackle a lingering project.",
     "Be generous with your time and attention today.", "Spend twenty minutes organizing your physical workspace."),
    ("The Moon's current transit highlights your emotional depth, urging you to trust your gut instincts over cold logic today.",
     "Seek out new opportunities for personal growth.", "Take a solitary walk to process your feelings."),
    ("A dynamic square from Mars pushes you to confront a lingering challenge. Channel this friction into productive action.",
     "Channel your frustration into a creative project.", "Do a high-intensity workout to burn off excess adrenaline.")
]


def _wordset(t):
    return {w.lower() for w in re.findall(r"[A-Za-z']+", t)}


def copies_example(text):
    ws = _wordset(text)
    return any(len(ws & _wordset(r)) / max(1, len(ws | _wordset(r))) >= 0.6 for r, _, _ in EXAMPLES)


def build_prompt(sf, avoid_openings, taken=(), overused_words=()):
    ex = "\n".join(f'  reading: "{r}"\n  love: "{l}"\n  tip: "{t}"\n' for r, l, t in EXAMPLES)
    themes = "\n".join(f"- {t}" for t in sf["themes"])
    taken_text = "\n".join(f"  * {t}" for t in taken) or "  (none yet)"
    
    overused_text = ""
    if overused_words:
        overused_text = f"\n- CRITICAL: Do NOT use the following words as they have been overused today: {', '.join(overused_words)}."
    
    return f"""Write a daily horoscope for {sf['sign']} for an Instagram audience.
CRITICAL LANGUAGE REQUIREMENT: Write the ENTIRE daily horoscope response (reading, love, tip) in fluent, elegant Classical Arabic (العربية الفصحى). Address the reader directly using second-person pronouns (أنت / لك). Do NOT write in English.
Voice: {VOICE}

SIGN CHARACTER:
{sf['sign']} is ruled by {sf['ruler']} and is traditionally associated with being {sf['nature']}.
Let this sign have a recognizable character. Show how this sign's specific temperament responds to today's transits.

TODAY'S PLANETARY PICTURE:
{themes}

ASTROLOGICAL INTERPRETATION RULES (CRITICAL):
- Never mention ANY zodiac sign by name, including {sf['sign']} itself. Address the reader directly as "you". 
- Use the supplied astrology themes as the factual basis. Explain the symbolic quality of these planetary influences in accessible, mature language.
- Do not invent placements, aspects, or transits that are not supplied.
- Do not write astrology jargon like "trine", "square", or "sextile". Translate them into human experiences.
- Make the astrology the subject. Connect the planetary energy to a specific life area, such as {sf['focus_area_today']}, but only if it fits naturally.
- Never use "will", "won't", "you'll", or "definitely". Use "may", "might", or "invites you to". Never predict specific events.
- No health, money, death, fear, legal, or investment predictions.

FORMAT REQUIREMENTS:
- reading: Two sentences (aim for 15-25 words). Lead with the planetary influence, then explain how the reader's specific sign will experience it.
- love: 6 to 12 words. Actionable advice on personal self-behavior, emotional regulation, or inner focus for today (e.g., "Control your anger", "Be generous with your time", "Seek new opportunities").
- tip: 5 to 10 words. A practical, free, safe suggestion related to {sf['tip_style']}. No purchases.

CONSTRAINTS:
- Do NOT begin the reading with: {avoid_openings or 'none'}.
- Your text must be entirely unique. Do not repeat phrasing or themes from other signs.
{taken_text}{overused_text}

Style examples for tone only. Never reuse their wording:
{ex}"""


def ask_ollama(prompt, seed, temperature=0.7):
    body = json.dumps({"model": MODEL, "prompt": prompt, "format": SCHEMA, "stream": False,
                       "options": {"temperature": temperature, "seed": seed,
                                   "num_predict": 250}}).encode()
    req = urllib.request.Request(f"{OLLAMA_URL}/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(json.loads(r.read())["response"])


def words(s):
    return re.findall(r"[A-Za-z']+", s)


STOP = set("a an the and or but to of in on for with at by from as is are be it its this that "
           "so up out your you you're yours today more very just can may could".split())


def clean(t):
    t = str(t).strip().replace("\u2019", "'").replace("\u2018", "'")
    t = t.replace("\u201c", '"').replace("\u201d", '"').replace("\u2014", ", ").replace("\u2013", "-")
    return re.sub(r"\s+", " ", t)


def content_words(t):
    out = set()
    for w in re.findall(r"[a-z']+", t.lower()):
        if w in STOP:
            continue
        out.add(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


SIM_LIMIT = {"reading": 4, "love": 3, "tip": 2} 


def opening(s, n=3):
    return " ".join(w.lower() for w in words(s)[:n])


def get_overused_words(today):
    all_words = []
    for r in today:
        all_words.extend(list(content_words(r["reading"])))
    counts = Counter(all_words)
    return [word for word, count in counts.items() if count >= 3]


def validate(sign, out, recent_openings, used_today, today=()):
    errs = []
    for field, (lo, hi) in LIMITS.items():
        text = out.get(field, "")
        if not isinstance(text, str) or not text.strip():
            errs.append(f"{field} empty")
            continue
        n = len(words(text))
        if not lo <= n <= hi:
            errs.append(f"{field} has {n} words")
        if BANNED.search(text):
            errs.append(f"{field} has a banned word")
        if EMOJI.search(text):
            errs.append(f"{field} has emoji or symbols")
            
    blob = " ".join(str(out.get(f, "")) for f in LIMITS)
    if PROMISE.search(blob):
        errs.append("makes a promise")
        
    for prev in today:
        for f, lim in SIM_LIMIT.items():
            overlap = len(content_words(out.get(f, "")) & content_words(prev.get(f, "")))
            if overlap >= lim:
                errs.append("too similar to another sign's text today")
                return errs
            
    others = [s for s in SIGNS if s.casefold() != sign.casefold()]
    for other in others:
        if re.search(rf"\b{re.escape(other)}\b", blob, re.I):
            errs.append(f"mentions another sign: {other}")
            break

    if copies_example(out.get("reading", "")):
        errs.append("copies a style example")
        
    op = opening(out.get("reading", ""))
    if op in recent_openings:
        errs.append("opening repeats recent post")
    if opening(out.get("reading", ""), 4) in used_today:
        errs.append(SOFT_ERROR)
        
    return errs


def db():
    con = sqlite3.connect(DB_PATH)
    con.execute("CREATE TABLE IF NOT EXISTS readings (day TEXT, sign TEXT, reading TEXT, love TEXT, tip TEXT)")
    return con


def recent_openings(sign, n=14):
    with db() as con:
        rows = con.execute("SELECT reading FROM readings WHERE sign=? ORDER BY day DESC LIMIT ?",
                           (sign, n)).fetchall()
    return {opening(r[0]) for r in rows}


def save_reading(day, sign, out):
    with db() as con:
        con.execute("INSERT INTO readings VALUES (?,?,?,?,?)",
                    (day, sign, out["reading"], out["love"], out["tip"]))


FALLBACK_CHARACTER = {
    "Aries": ("bold and pioneering", "courageous", "channel your physical energy into a demanding task"),
    "Taurus": ("steady and sensual", "grounded", "indulge in a comforting sensory experience"),
    "Gemini": ("curious and versatile", "communicative", "read an article on a completely new topic"),
    "Cancer": ("nurturing and intuitive", "empathetic", "create a cozy, safe environment at home"),
    "Leo": ("expressive and warm", "radiant", "dedicate time to a creative passion project"),
    "Virgo": ("analytical and precise", "practical", "organize a cluttered corner of your space"),
    "Libra": ("diplomatic and aesthetic", "harmonious", "curate a peaceful and beautiful environment"),
    "Scorpio": ("intense and strategic", "perceptive", "write down your deepest observations"),
    "Sagittarius": ("adventurous and philosophical", "optimistic", "explore a new idea or perspective"),
    "Capricorn": ("ambitious and disciplined", "resilient", "strategize your next professional milestone"),
    "Aquarius": ("independent and visionary", "innovative", "brainstorm a solution to a community issue"),
    "Pisces": ("imaginative and compassionate", "dreamy", "spend time engaging with art or music"),
}

FALLBACK_LOVE = {
    "Aries": "Channel your fiery energy into a productive task.",
    "Taurus": "Ground yourself before making a stubborn decision.",
    "Gemini": "Focus your restless mind on one single task.",
    "Cancer": "Set a boundary to protect your emotional energy.",
    "Leo": "Share your warmth without needing validation.",
    "Virgo": "Let go of the need for perfection today.",
    "Libra": "Make a decision based on your own needs today.",
    "Scorpio": "Release the need to control the outcome.",
    "Sagittarius": "Pause before you promise more than you can deliver.",
    "Capricorn": "Allow yourself to rest without feeling guilty.",
    "Aquarius": "Connect with your emotions, not just your logic.",
    "Pisces": "Set a clear boundary with someone draining you.",
}

ARABIC_FALLBACK = {
    "Aries": ("تحمل طاقة اليوم حماسة دافعة لإنجاز المهام المؤجلة بحزم وثقة وروح قيادية.", "عاطفياً: كن صبوراً مع من تحب.", "نصيحة اليوم: وجّه طاقتك الكبيرة نحو مشروع عملي منتج."),
    "Taurus": ("الاستقرار النفسي والهدوء هما مفتاحا نجاحك في التعامل مع مستجدات اليوم.", "عاطفياً: استمتع بلحظات مريحة تمنحك السكينة.", "نصيحة اليوم: تذوق طعاماً مفضلاً يمنحك الراحة."),
    "Gemini": ("فضولك الفكري يقودك اليوم لاكتشاف أفكار وحلول مبتكرة ومثيرة للاهتمام.", "عاطفياً: تواصل بصراحة مع المقربين.", "نصيحة اليوم: اقرأ مقالاً جديداً يوسع مداركك."),
    "Cancer": ("حدسك الداخلي قوي اليوم، فلا تتردد في اتباعه لحل الأمور العالقة بحكمة.", "عاطفياً: وفّر أجواء دافئة ومريحة لمن تحب.", "نصيحة اليوم: اعتنِ برحتك النفسية والمنزلية."),
    "Leo": ("جاذبيتك في أعلى مستوياتها، وتتألق في محيطك المهني والاجتماعي بثقة.", "عاطفياً: عبّر عن مشاعرك بدفء ووضوح.", "نصيحة اليوم: امنح وقتاً لموهبتك الإبداعية."),
    "Virgo": ("دقتك وتنظيمك المحكم يساعدانك على إنجاز المهام بأعلى كفاءة ونجاح.", "عاطفياً: قدّم المساعدة لمن يحتاجها حولك.", "نصيحة اليوم: رتّب مساحتك الشخصية لتصفية ذهتك."),
    "Libra": ("تبحث اليوم عن التوازن والانسجام في علاقاتك وقراراتك الشخصية.", "عاطفياً: اصنع أجواء هادئة وجميلة حولك.", "نصيحة اليوم: استمع لموسيقى هادئة تصفي ذهتك."),
    "Scorpio": ("عمق تفكيرك ونظرتك الثاقبة يكشفان لك حقائق جديدة ومفيدة للغاية.", "عاطفياً: كن صادقاً وشفافاً في مشاعرك.", "نصيحة اليوم: دوّن أفكارك الشخصية العميقة."),
    "Sagittarius": ("روح المغامرة والتفاؤل تفتح أمامك أبواباً وفرصاً جديدة واعدة.", "عاطفياً: شارك من تحب تفاؤلك وطاقتك.", "نصيحة اليوم: ابحث عن معرفة جديدة توسع آفاقك."),
    "Capricorn": ("صبرك وعزيمتك الراسخة يمهدان الطريق لتحقيق أهدافك طويلة الأمد.", "عاطفياً: حافظ على التوازن بين العمل والاهتمام بالأسرة.", "نصيحة اليوم: خطط لخطواتك القادمة بحكمة."),
    "Aquarius": ("أفكارك المستقبلية غير التقليدية تلهم كل من حولك اليوم بإبداع.", "عاطفياً: انفتح على وجهات نظر جديدة ومبتكرة.", "نصيحة اليوم: ابتكر حلولاً جديدة لمشكلة قديمة."),
    "Pisces": ("خيالك الخصب وإبداعك الفني في أوج طاقتهما اليوم لتنفيذ أحلامك.", "عاطفياً: عبّر عن تعاطفك وحنانك لمن تحب.", "نصيحة اليوم: استمع لموسيقى مهدئة تلهم روحك.")
}

def fallback(sf):
    sign = sf["sign"]
    reading_text, love_text, tip_text = ARABIC_FALLBACK.get(sign, (
        "تأملات فلكية تدعوك للتوازن والتفكير الإيجابي اليوم.",
        "عاطفياً: تواصل بصراحة مع من تحب.",
        "نصيحة اليوم: خذ وقتاً للاسترخاء والتأمل."
    ))
    return {
        "reading": reading_text,
        "love": love_text,
        "tip": tip_text
    }


def generate_reading(sign, facts, recent, used_today, overused_words, ask=ask_ollama, today=(), salt=0):
    sf = sign_facts(sign, facts)
    # The 'salt' parameter changes the seed, giving the AI a completely fresh start
    seed0 = zlib.crc32(f"{facts['date']}{sign}{salt}".encode()) % 2**31
    last_errs = []
    for attempt in range(MAX_ATTEMPTS):
        avoid = ", ".join(sorted(recent | used_today))
        taken = [f"{p['reading'][:60]}... | {p['love']} | {p['tip']}" for p in today][-11:]
        try:
            out = ask(build_prompt(sf, avoid, taken, overused_words), seed0 + attempt, 0.7 + 0.1 * attempt)
        except Exception as e:                     
            last_errs = [f"request failed: {e}"]
            continue
        out = {k: clean(out.get(k, "")) for k in LIMITS}
        last_errs = validate(sign, out, recent, used_today, today)
        last_try = attempt == MAX_ATTEMPTS - 1
        hard_errs = [e for e in last_errs if e not in SOFT_ERRORS]
        if last_try and not hard_errs:
            last_errs = []
        if not last_errs:
            return {**out, "attempts": attempt + 1, "fallback": False}
    print(f"  [{sign}] using fallback after {MAX_ATTEMPTS} tries: {last_errs}", file=sys.stderr)
    return {**fallback(sf), "attempts": MAX_ATTEMPTS, "fallback": True}


def generate_day(day, only=None, save=False, ask=ask_ollama):
    facts = day_facts(day)
    results, used_today, today = {}, set(), []
    
    for sign in ([only] if only else SIGNS):
        overused_words = get_overused_words(today)
        
        fallback_retries = 0
        while True:
            try:
                r = generate_reading(sign, facts, recent_openings(sign), used_today, overused_words, ask, today, salt=fallback_retries)
            except Exception as e:
                print(f"  [{sign}] unexpected error, using fallback: {e!r}", file=sys.stderr)
                r = {**fallback(sign_facts(sign, facts)), "attempts": 0, "fallback": True}
            
            # If it succeeded, break out of the loop!
            if not r["fallback"]:
                break
                
            fallback_retries += 1
            if fallback_retries > MAX_FALLBACK_RETRIES:
                print(f"  [{sign}] accepting fallback after {MAX_FALLBACK_RETRIES} full retries.", file=sys.stderr)
                break
                
            print(f"  [{sign}] hit fallback. Auto-retrying with new seeds (Retry {fallback_retries}/{MAX_FALLBACK_RETRIES})...", file=sys.stderr)
            time.sleep(1)

        used_today.add(opening(r["reading"], 4))
        r["reading"] = translate_to_arabic(r["reading"])
        r["love"] = translate_to_arabic(r["love"])
        r["tip"] = translate_to_arabic(r["tip"])
        today.append(r)
        results[sign] = r
        if save:
            save_reading(day.isoformat(), sign, r)
        print(f"  {sign}: done ({r['attempts']} attempt(s){', FALLBACK' if r['fallback'] else ''})",
              file=sys.stderr)
              
    return {"date": day.isoformat(), "facts": facts, "readings": results}


def print_summary(day):
    print()
    for sign, r in day["readings"].items():
        flag = "  [FALLBACK]" if r["fallback"] else ""
        print(f"{sign}{flag}\n  {r['reading']}\n  Love: {r['love']}\n  Tip:  {r['tip']}\n")


def save_json(day):
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"readings_{day['date']}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(day, f, indent=2, ensure_ascii=False)
    return path


if __name__ == "__main__":
    args = sys.argv[1:]
    only = args[args.index("--sign") + 1].capitalize() if "--sign" in args else None
    if only and only not in SIGNS:
        sys.exit(f"Unknown sign {only}. Use one of: {', '.join(SIGNS)}")
    pos = [a for a in args if re.fullmatch(r"\d{4}-\d{2}-\d{2}", a)]
    d = date.fromisoformat(pos[0]) if pos else date.today()
    day = generate_day(d, only, "--save" in args)
    if "--json" in args:
        print(json.dumps(day, indent=2, ensure_ascii=False))
    else:
        print_summary(day)
    print(f"Full JSON saved to: {save_json(day)}")