"""
music.py - picks a licensed track + start time for each Reel and builds the credit line.

Setup:
    1. Put the mp3 files in the "audio" folder next to this script.
    2. List every track in tracks.json (title, artist, license, where you downloaded it,
       and "segments": start seconds + mood of the good parts).
    3. Check it:   python music.py --list

Moods used by the Reel pipeline: calm, tender, uplifting, dramatic.
    python music.py --pick 2026-12-01 --mood calm      # preview a pick (not recorded)

Only add music whose license you have read and that allows use on Instagram.
"""
import json
import os
import random
import sys
import zlib
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
TRACKS = os.path.join(HERE, "tracks.json")
HISTORY = os.path.join(HERE, "output", "music_history.json")
REQUIRED = ["id", "file", "title", "artist", "source_url", "license", "license_url", "segments"]

FORMAT_MOOD = {"cosmic_weather": "calm", "moon_mood": "calm", "theme_forecast": "tender",
               "top3": "uplifting", "spotlight": "uplifting", "send_friend": "uplifting",
               "event_alert": "dramatic"}


def load_tracks():
    with open(TRACKS, encoding="utf-8-sig") as f:
        tracks = json.load(f)["tracks"]
    for t in tracks:
        missing = [k for k in REQUIRED if not t.get(k)]
        if missing:
            raise ValueError(f"track {t.get('id', '?')}: missing {', '.join(missing)} in tracks.json")
        t["path"] = os.path.join(HERE, *t["file"].split("/"))
    return tracks


def credit_line(t, edited=True):
    s = (f'Music: "{t["title"]}" by {t["artist"]} - {t["source_url"]} - '
         f'licensed under {t["license"]} ({t["license_url"]}).')
    return s + (" Edited: trimmed and faded." if edited else "")


def _history():
    if os.path.exists(HISTORY):
        with open(HISTORY, encoding="utf-8-sig") as f:
            return json.load(f)
    return []


def pick(day, mood=None, avoid_days=10, record=True):
    """Choose (track, segment) with a dynamic daily offset so each day starts at a different part."""
    tracks = [t for t in load_tracks() if os.path.exists(t["path"])]
    if not tracks:
        raise FileNotFoundError("No audio files found. Put your mp3 files in the audio folder (see tracks.json).")
    options = [(t, s) for t in tracks for s in t["segments"]]
    pool = [o for o in options if mood is None or o[1]["mood"] == mood] or options   # unknown mood -> any
    hist = _history()
    last_used = {(h["id"], h["start"]): h["day"] for h in hist}
    cutoff = (day - timedelta(days=avoid_days)).isoformat()
    fresh = [o for o in pool if last_used.get((o[0]["id"], o[1]["start"]), "0000") < cutoff]
    if not fresh:                                         # everything used recently: take the oldest use
        fresh = sorted(pool, key=lambda o: last_used.get((o[0]["id"], o[1]["start"]), "0000"))[:1]
    t, s = random.Random(day.toordinal()).choice(fresh)

    # Dynamic daily offset (0 to 14 seconds shift) so every reel starts with a different part of the soundtrack
    day_hash = zlib.crc32(f"{day.isoformat()}{t['id']}{s['start']}".encode())
    dynamic_offset = day_hash % 15
    start_time = max(0, s["start"] + dynamic_offset)

    if record:
        os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
        hist = [h for h in hist if h["day"] != day.isoformat()] + [{"day": day.isoformat(), "id": t["id"], "start": s["start"]}]
        with open(HISTORY, "w", encoding="utf-8") as f:
            json.dump(hist[-200:], f, indent=1)
    return {"path": t["path"], "start": start_time, "mood": s["mood"], "title": t["title"],
            "artist": t["artist"], "credit": credit_line(t)}


def list_tracks():
    try:
        tracks = load_tracks()
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"Problem with tracks.json: {e}")
    ok = 0
    for t in tracks:
        found = os.path.exists(t["path"])
        ok += found
        moods = ", ".join(f"{s['mood']}@{s['start']}s" for s in t["segments"])
        print(f"{'OK     ' if found else 'MISSING'} {t['title']} - {t['artist']} [{t['license']}]  {moods}")
        if not found:
            print(f"        file not found: {t['file']}")
    print(f"\n{ok} of {len(tracks)} track file(s) found.")
    if tracks:
        print("\nCredit line that will be added to captions:\n  " + credit_line(tracks[0]))


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--pick" in a:
        d = date.fromisoformat(a[a.index("--pick") + 1])
        m = a[a.index("--mood") + 1] if "--mood" in a else None
        print(json.dumps(pick(d, m, record=False), indent=2))
    else:
        list_tracks()
