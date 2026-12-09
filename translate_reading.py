"""
translate_reading.py - translates an English readings JSON file into Arabic.
"""
import json
import os
import sys
import urllib.parse
import urllib.request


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


def process_file(json_path):
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    if "readings" in data:
        for sign, r in data["readings"].items():
            r["reading"] = translate_to_arabic(r.get("reading", ""))
            r["love"] = translate_to_arabic(r.get("love", ""))
            r["tip"] = translate_to_arabic(r.get("tip", ""))

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Successfully translated {json_path} into Arabic.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        process_file(sys.argv[1])
