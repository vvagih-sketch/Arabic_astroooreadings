"""
sync_and_translate_today.py - copies ZODIAC READINGS output for the given date, translates to Arabic, and runs designer & reels.
"""
import json
import os
import shutil
import sys
import urllib.parse
import urllib.request
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ZODIAC_OUT = r"D:\ZODIAC CHANNEL GURU\ZODIAC READINGS\output"
AR_OUT = os.path.join(HERE, "output")

date_file = os.path.join(HERE, "current_date.txt")
if len(sys.argv) > 1:
    DAY = sys.argv[1]
elif os.path.exists(date_file):
    with open(date_file, encoding="utf-8") as f:
        DAY = f.read().strip()
else:
    DAY = "2026-12-09"


def translate_to_arabic(text):
    if not text or not isinstance(text, str):
        return text
    try:
        url = f"https://api.mymemory.translated.net/get?q={urllib.parse.quote(text)}&langpair=en|ar"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            res = json.loads(r.read())
            translated = res.get("responseData", {}).get("translatedText", "")
            return translated if translated else text
    except Exception:
        return text


def main():
    print(f"1. Copying readings JSON for {DAY} from ZODIAC READINGS...")
    src_json = os.path.join(ZODIAC_OUT, f"readings_{DAY}.json")
    dst_json = os.path.join(AR_OUT, f"readings_{DAY}.json")
    os.makedirs(AR_OUT, exist_ok=True)
    if not os.path.exists(src_json):
        sys.exit(f"Error: {src_json} not found. Run ZODIAC READINGS writer.py first for {DAY}.")
    shutil.copy(src_json, dst_json)

    with open(dst_json, encoding="utf-8") as f:
        data = json.load(f)

    if "readings" in data:
        for sign, r in data["readings"].items():
            r["reading"] = translate_to_arabic(r.get("reading", ""))
            r["love"] = translate_to_arabic(r.get("love", ""))
            r["tip"] = translate_to_arabic(r.get("tip", ""))

    with open(dst_json, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("Translated readings JSON successfully.")

    print("2. Copying and translating reel script & caption...")
    src_folder = os.path.join(ZODIAC_OUT, DAY)
    dst_folder = os.path.join(AR_OUT, DAY)
    os.makedirs(dst_folder, exist_ok=True)

    script_path = os.path.join(src_folder, "reel_script.json")
    if os.path.exists(script_path):
        with open(script_path, encoding="utf-8") as f:
            script = json.load(f)
        script["hook"] = translate_to_arabic(script.get("hook", ""))
        script["body"] = translate_to_arabic(script.get("body", ""))
        script["cta"] = translate_to_arabic(script.get("cta", ""))
        with open(os.path.join(dst_folder, "reel_script.json"), "w", encoding="utf-8") as f:
            json.dump(script, f, indent=2, ensure_ascii=False)

    cap_path = os.path.join(src_folder, "caption.txt")
    if os.path.exists(cap_path):
        with open(cap_path, encoding="utf-8") as f:
            cap_text = f.read()
        ar_cap = translate_to_arabic(cap_text)
        with open(os.path.join(dst_folder, "caption.txt"), "w", encoding="utf-8") as f:
            f.write(ar_cap)

    python_exe = sys.executable
    print("3. Running designer.py...")
    subprocess.run([python_exe, "designer.py", DAY], check=True)

    print("4. Running reels.py...")
    subprocess.run([python_exe, "reels.py", DAY], check=True)

    print("5. Running reel_maker.py...")
    subprocess.run([python_exe, "reel_maker.py", DAY], check=True)

    print("All steps completed successfully for Arabic channel!")


if __name__ == "__main__":
    main()
