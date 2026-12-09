"""
reels.py - makes the daily Reel script and cover from writer.py's output for a date in Arabic.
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
from designer import ACCENT, GOLD, BODY, MUTED, AR_SIGNS, AR_ELEMENTS, AR_MOON_PHASES, AR_MONTHS, AR_WEEKDAYS, ar

FORMATS = {"moon_favorites", "love_forecast", "sign_spotlight", "share_this"}

AR_DESCRIBE = {
    "Aries": "لا ينتظر الإشارة الخضراء أبداً",
    "Taurus": "لن يفوت وجبة تحلية لذيذة",
    "Gemini": "لديه 14 نافذة متصفح و3 محادثات مفتوحة",
    "Cancer": "يتذكر كل عيد ميلاد بدقة",
    "Leo": "يدخل المكان وكأنها سجادة حمراء",
    "Virgo": "خططه منظمة ومرتبة بالكامل مسبقاً",
    "Libra": "ما زال غير قادر على اختيار المطعم المناسب",
    "Scorpio": "يعرف كل شيء ولا يقول شيئاً",
    "Sagittarius": "دائماً على بعد رحلة طيران واحدة من مكان جديد",
    "Capricorn": "يجيب على رسائل البريد الإلكتروني الساعة 6 صباحاً",
    "Aquarius": "لديه نظرية خاصة حول كل شيء في الحياة",
    "Pisces": "يبكي مع الإعلانات التجارية ويعني ذلك بصدق"
}

SEASON_VIBE = {
    "Aries": "بدايات جريئة وطاقة عالية",
    "Taurus": "الراحة والصبر ومتعة اللحظة",
    "Gemini": "الأفكار المتدفقة والتواصل الحيوي",
    "Cancer": "الدفء العائلي والحدس العميق",
    "Leo": "حضور ساطع وثقة بالنفس",
    "Virgo": "الدقة والنظام والصفاء الذهني",
    "Libra": "التوازن والجمال والانسجام",
    "Scorpio": "الشغف والعمق والتحول الداخلي",
    "Sagittarius": "التفاؤل واستكشاف آفاق جديدة",
    "Capricorn": "الطموح والانضباط والنجاح",
    "Aquarius": "الرؤية المستقبلية والأفكار الفريدة",
    "Pisces": "الإبداع الفني والتعاطف اللطيف"
}


def pick_format(facts, hist):
    recent = [h.get("format") for h in hist[-6:]]
    avail = [f for f in FORMATS if f not in recent]
    if not avail:
        avail = list(FORMATS)
    return random.choice(avail)


def build_script(day, fmt):
    facts = day["facts"]
    readings = day["readings"]
    moon_sign = facts["moon_sign"]
    moon_el = facts["moon_element"]

    matching_signs = [s for s in SIGNS if ELEMENT[s] == moon_el]
    fav_sign = matching_signs[0] if matching_signs else moon_sign
    fav_ar = AR_SIGNS[fav_sign]
    moon_sign_ar = AR_SIGNS[moon_sign]

    if fmt == "moon_favorites":
        hook = f"الأبراج التي يحبها القمر اليوم"
        body_text = f"القمر في برج {moon_sign_ar}.\n\nالطاقة اليوم تدعم مواليد عناصر {AR_ELEMENTS[moon_el]} وتحديداً برج {fav_ar}."
        cta = "اختر برجك في التعليقات للحصول على قراءة خاصة ✨"
    elif fmt == "love_forecast":
        hook = f"توقعات الحب اليوم مع القمر في {moon_sign_ar}"
        body_text = f"الطاقة العاطفية في أوجها.\n\n{fav_ar}، افتح قلبك للطاقة الإيجابية واترك التواصل الصادق يرشدك."
        cta = "شارك هذا الفيديو لمن تحب 💙"
    elif fmt == "sign_spotlight":
        target = fav_sign
        desc = AR_DESCRIBE[target]
        target_ar = AR_SIGNS[target]
        hook = f"برج {target_ar} اليوم"
        body_text = f"مواليد برج {target_ar}:\n\n{desc}.\n\n{SEASON_VIBE[target]}."
        cta = f"من يعرف برج {target_ar}؟ امنحه إشارة في التعليقات!"
    else:
        target = moon_sign
        target_ar = AR_SIGNS[target]
        hook = f"رسالة خاصة لمواليد برج {target_ar}"
        body_text = f"طاقة القمر في برجك تفتح لك أبواباً جديدة وتمنحك صفاءً ذهنياً فريداً."
        cta = "احفظ الفيديو وارسله لصديق يحتاج هذه الرسالة 🌙"

    return {
        "format": fmt,
        "hook": hook,
        "body": body_text,
        "cta": cta
    }


def make_cover(script, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    img = Image.new("RGBA", (1080, 1920), (15, 12, 28, 255))
    d = ImageDraw.Draw(img)

    # Header badge
    d.rounded_rectangle((240, 400, 840, 500), 24, fill=(45, 35, 75, 240), outline=GOLD + (200,), width=3)
    d.text((540, 450), ar("✨ توقعات الأبراج اليومية ✨"), font=D.body(32, 600), fill=GOLD, anchor="mm")

    # Hook text box
    d.rounded_rectangle((90, 600, 990, 1100), 40, fill=(25, 20, 45, 230), outline=ACCENT["water"] + (180,), width=3)

    hook_lines = D.wrap(script["hook"], D.head(72), 820)
    y = 720
    for ln in hook_lines:
        d.text((540, y), ar(ln), font=D.head(72), fill=BODY, anchor="mm")
        y += 90

    # Footer handle
    d.text((540, 1720), ar("@astroooreadings_arabic"), font=D.body(28, 600), fill=MUTED, anchor="mm")

    path = os.path.join(out_dir, "reel_cover.jpg")
    img.convert("RGB").save(path, "JPEG", quality=95)
    return path


def make_reel(day_str, format_override=None):
    day = date.fromisoformat(day_str)
    readings_path = os.path.join("output", day_str, f"readings_{day_str}.json")
    if not os.path.exists(readings_path):
        readings_path = os.path.join("output", f"readings_{day_str}.json")
    if not os.path.exists(readings_path):
        sys.exit(f"Run writer.py for {day_str} first.")

    with open(readings_path, encoding="utf-8") as f:
        data = json.load(f)

    hist_path = os.path.join("output", "reel_history.json")
    hist = []
    if os.path.exists(hist_path):
        with open(hist_path, encoding="utf-8") as f:
            hist = json.load(f)

    fmt = format_override or pick_format(data["facts"], hist)
    script = build_script(data, fmt)

    out_dir = os.path.join("output", day_str)
    cover_path = make_cover(script, out_dir)

    # Save script json
    with open(os.path.join(out_dir, "reel_script.json"), "w", encoding="utf-8") as f:
        json.dump(script, f, indent=2, ensure_ascii=False)

    # Save caption
    caption = f"{script['hook']}\n\n{script['body']}\n\n{script['cta']}\n\n#horoscope #dailyhoroscope #astrology #zodiac #zodiacsigns #توقعات_الأبراج #الأبراج"
    with open(os.path.join(out_dir, "reel_caption.txt"), "w", encoding="utf-8") as f:
        f.write(caption)

    # Update history
    hist.append({"day": day_str, "format": fmt})
    os.makedirs(os.path.dirname(hist_path), exist_ok=True)
    with open(hist_path, "w", encoding="utf-8") as f:
        json.dump(hist[-100:], f, indent=1)

    print(f"Format: {fmt:15} Hook: {script['hook']}")


if __name__ == "__main__":
    day_str = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    fmt = None
    if "--format" in sys.argv:
        fmt = sys.argv[sys.argv.index("--format") + 1]
    make_reel(day_str, fmt)
