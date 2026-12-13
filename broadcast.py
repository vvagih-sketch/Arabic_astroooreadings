"""
broadcast.py (Arabic) - Sends the daily Arabic reading to everyone in users.json.
"""
import json
import os
import sys
import re
import urllib.request
import urllib.parse
import asyncio
from datetime import date

import re
raw_tok = os.environ.get("TG_BOT_TOKEN") or ""
BOT_TOKEN = re.sub(r"\s+", "", raw_tok)
if not BOT_TOKEN:
    import re
raw_tok = os.environ.get("TG_BOT_TOKEN") or ""
BOT_TOKEN = re.sub(r"\s+", "", raw_tok)

HERE = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.path.join(HERE, "users.json")

AR_SIGNS_MAP = {
    "Aries": "الحمل ♈", "Taurus": "الثور ♉", "Gemini": "الجوزاء ♊", "Cancer": "السرطان ♋",
    "Leo": "الأسد ♌", "Virgo": "العذراء ♍", "Libra": "الميزان ♎", "Scorpio": "العقرب ♏",
    "Sagittarius": "القوس ♐", "Capricorn": "الجدي ♑", "Aquarius": "الدلو ♒", "Pisces": "الحوت ♓"
}


async def send_daily_readings(day_str):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(day_str)):
        print(f"Skipping broadcast: invalid date format '{day_str}'.")
        return

    json_path = os.path.join(HERE, "output", f"readings_{day_str}.json")
    if not os.path.exists(json_path):
        json_path = os.path.join(HERE, "output", day_str, f"readings_{day_str}.json")
    if not os.path.exists(json_path):
        print(f"Missing readings for {day_str}.")
        return

    with open(json_path, encoding="utf-8-sig") as f:
        day_data = json.load(f)

    if not os.path.exists(USERS_FILE):
        print("No users.json found. Nobody is subscribed yet.")
        return

    with open(USERS_FILE, encoding="utf-8-sig") as f:
        users = json.load(f)

    sent = 0
    for chat_id, sign in users.items():
        reading = day_data["readings"].get(sign)
        if reading:
            sign_ar = AR_SIGNS_MAP.get(sign, sign)
            msg = f"✨ *توقعات برج {sign_ar} اليوم:*\n\n{reading['reading']}\n\n💖 *عاطفياً:* {reading['love']}\n💡 *نصيحة اليوم:* {reading['tip']}"
            data = urllib.parse.urlencode({
                "chat_id": chat_id,
                "text": msg,
                "parse_mode": "Markdown"
            }).encode()

            try:
                req = urllib.request.Request(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", data=data)
                urllib.request.urlopen(req)
                sent += 1
            except Exception as e:
                print(f"Failed to send to {chat_id}: {e}")

    print(f"Arabic Broadcast complete. Sent to {sent} users.")


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    asyncio.run(send_daily_readings(d))
