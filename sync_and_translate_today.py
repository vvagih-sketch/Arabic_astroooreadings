"""
sync_and_translate_today.py - copies the ENGLISH readings for a date from ZODIAC READINGS, and the English reel_script.json, then builds the Arabic
carousel and Arabic reel from them. Translation is done by Ollama inside designer.py / reels.py (cached), so Ollama must be running.

    python sync_and_translate_today.py 2026-12-09
    python sync_and_translate_today.py 2026-12-09 --slideshow     # also make reel_slideshow.mp4 from the carousel images
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ZODIAC_OUT = r"D:\ZODIAC CHANNEL GURU\ZODIAC READINGS\output"
AR_OUT = os.path.join(HERE, "output")

args = [a for a in sys.argv[1:] if not a.startswith("--")]
date_file = os.path.join(HERE, "current_date.txt")
if args:
    DAY = args[0]
elif os.path.exists(date_file):
    with open(date_file, encoding="utf-8") as f:
        DAY = f.read().strip()
else:
    DAY = "2026-12-09"


def run(script):
    subprocess.run([sys.executable, script, DAY], cwd=HERE, check=True)


def main():
    print(f"1. Copying English readings JSON for {DAY} ...")
    src = os.path.join(ZODIAC_OUT, f"readings_{DAY}.json")
    if not os.path.exists(src):
        sys.exit(f"Error: {src} not found. Run ZODIAC READINGS writer.py first for {DAY}.")
    os.makedirs(AR_OUT, exist_ok=True)
    shutil.copy(src, os.path.join(AR_OUT, f"readings_{DAY}.json"))      # stays English; designer/reels translate it
    es = os.path.join(ZODIAC_OUT, DAY, "reel_script.json")               # the English reel: same format, hook and scenes
    if os.path.exists(es):
        os.makedirs(os.path.join(AR_OUT, DAY), exist_ok=True)
        shutil.copy(es, os.path.join(AR_OUT, DAY, "en_reel_script.json"))
    else:
        print(f"   (no English reel_script.json for {DAY}: run the English reels.py first, or the Arabic reel step will stop)")

    print("2. Arabic carousel (designer.py) ...")
    run("designer.py")
    print("3. Arabic reel (reels.py) ...")
    run("reels.py")
    if "--slideshow" in sys.argv:
        print("4. Slideshow reel (reel_maker.py) ...")
        run("reel_maker.py")
    print("All steps completed for the Arabic channel.")


if __name__ == "__main__":
    main()
