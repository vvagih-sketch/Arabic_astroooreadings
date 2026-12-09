"""
translate_reading.py - translates an English readings JSON into Arabic with Ollama (same model as writer.py).
Usage:  python translate_reading.py output/readings_2026-12-09.json

You do not have to run this: designer.py and reels.py translate on the fly and cache every sentence in
output/translations_ar.json. Use it only if you want the readings JSON itself to be Arabic.
"""
import json
import sys

import designer as D


def process_file(json_path):
    with open(json_path, encoding="utf-8-sig") as f:
        data = json.load(f)
    data = D.arabic_day(data)                      # reading / love / tip of all 12 signs
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Translated {json_path} into Arabic.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python translate_reading.py <readings_json>")
    try:
        process_file(sys.argv[1])
    except RuntimeError as e:
        sys.exit(str(e))
