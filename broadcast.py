"""
broadcast.py (Arabic) - Sends the daily reading once per day in 100% Arabic to subscribers in users.json for @Astroooreadings_AR_bot.
"""
import json
import os
import re
import sys
import urllib.request
import urllib.parse
import asyncio
from datetime import datetime, timezone

raw_tok = os.environ.get("TG_BOT_TOKEN") or ""
BOT_TOKEN = re.sub(r"\s+", "", raw_tok)

HERE = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.path.join(HERE, "users.json")
HISTORY_FILE = os.path.join(HERE, "telegram_history.json")

AR_SIGNS_MAP = {
    "Aries": "الحمل ♈", "Taurus": "الثور ♉", "Gemini": "الجوزاء ♊", "Cancer": "السرطان ♋",
    "Leo": "الأسد ♌", "Virgo": "العذراء ♍", "Libra": "الميزان ♎", "Scorpio": "العقرب ♏",
    "Sagittarius": "القوس ♐", "Capricorn": "الجدي ♑", "Aquarius": "الدلو ♒", "Pisces": "الحوت ♓"
}

def has_ar(text):
    return any("\u0600" <= c <= "\u06FF" for c in str(text or ""))

def translate_google(text):
    try:
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=ar&dt=t&q={urllib.parse.quote(text)}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            res = json.loads(r.read())
            if res and isinstance(res, list) and res[0]:
                return "".join([part[0] for part in res[0] if part and part[0]]).strip()
    except Exception:
        pass
    return text

def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8-sig") as f:
                return json.load(f)
        except Exception:
            return default
    return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def load_translations_cache():
    cache = {}
    for p in [os.path.join(HERE, "output", "translations_ar.json"), os.path.join(HERE, "data", "translations_ar.json")]:
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8-sig") as f:
                    cache.update(json.load(f))
            except Exception:
                pass
    return cache

def translate_block(text, trans_cache):
    if not text or not isinstance(text, str):
        return ""
    text_clean = text.strip()
    if has_ar(text_clean):
        return text_clean
    if text_clean in trans_cache:
        return trans_cache[text_clean]

    sentences = re.split(r"(?<=[.!?])\s+", text_clean)
    translated_parts = []
    for s in sentences:
        s_clean = s.strip()
        if not s_clean:
            continue
        if s_clean in trans_cache:
            translated_parts.append(trans_cache[s_clean])
        else:
            g_out = translate_google(s_clean)
            if g_out and g_out != s_clean:
                trans_cache[s_clean] = g_out
                translated_parts.append(g_out)
            else:
                translated_parts.append(s_clean)

    return " ".join(translated_parts)

def get_target_date():
    if len(sys.argv) > 1 and re.match(r"^\d{4}-\d{2}-\d{2}$", sys.argv[1]):
        return sys.argv[1]
    sched_path = os.path.join(HERE, "schedule.json")
    if os.path.exists(sched_path):
        try:
            with open(sched_path, encoding="utf-8") as f:
                sched = json.load(f)
            for item in reversed(sched):
                if item.get("status") in ("published", "approved"):
                    m = re.match(r"^(\d{4}-\d{2}-\d{2})", item.get("id", ""))
                    if m:
                        return m.group(1)
        except Exception:
            pass
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")

async def send_daily_readings(day_str):
    json_path = os.path.join(HERE, "data", f"readings_{day_str}.json")
    if not os.path.exists(json_path):
        json_path = os.path.join(HERE, "output", f"readings_{day_str}.json")
    if not os.path.exists(json_path):
        print(f"Missing readings for {day_str}.")
        return

    with open(json_path, encoding="utf-8-sig") as f:
        day_data = json.load(f)

    users = load_json(USERS_FILE, {})
    if not users:
        print("No users.json found. Nobody is subscribed yet.")
        return

    history = load_json(HISTORY_FILE, {})
    day_history = history.setdefault(day_str, {})
    trans_cache = load_translations_cache()

    sent = 0
    for chat_id, sign in users.items():
        if day_history.get(str(chat_id)):
            print(f"Already sent {day_str} reading to {chat_id}, skipping.")
            continue

        reading = day_data["readings"].get(sign)
        if reading:
            sign_ar = AR_SIGNS_MAP.get(sign, sign)
            ar_r = translate_block(reading.get('reading', ''), trans_cache)
            ar_l = translate_block(reading.get('love', ''), trans_cache)
            ar_t = translate_block(reading.get('tip', ''), trans_cache)
            msg = f"✨ *توقعات برجك اليوم ({sign_ar}) - {day_str}:*\n\n{ar_r}\n\n💖 *في الحب:* {ar_l}\n💡 *نصيحة اليوم:* {ar_t}"

            data = urllib.parse.urlencode({
                "chat_id": chat_id,
                "text": msg,
                "parse_mode": "Markdown"
            }).encode()

            try:
                req = urllib.request.Request(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data=data)
                urllib.request.urlopen(req)
                day_history[str(chat_id)] = True
                sent += 1
            except Exception as e:
                print(f"Failed to send to {chat_id}: {e}")

    save_json(HISTORY_FILE, history)
    print(f"Broadcast complete for {day_str}. Sent to {sent} new users.")

if __name__ == "__main__":
    d0 = get_target_date()
    asyncio.run(send_daily_readings(d0))
