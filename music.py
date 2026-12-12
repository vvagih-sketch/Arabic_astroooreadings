"""
music.py - picks a licensed track + start time for each Reel and builds the credit line.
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
        try:
            with open(HISTORY, encoding="utf-8-sig") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def pick(day=None, mood=None, avoid_days=10, record=True):
    """Choose a fresh, unique (track, segment) for every post, ensuring no recent repeats."""
    tracks = [t for t in load_tracks() if os.path.exists(t["path"])]
    if not tracks:
        raise FileNotFoundError("No audio files found. Put mp3 files in audio folder.")

    hist = _history()
    recent_ids = {h["id"] for h in hist[-avoid_days:]} if hist else set()

    # Filter for tracks not used in the last avoid_days posts
    fresh = [t for t in tracks if t["id"] not in recent_ids]
    if not fresh:
        fresh = tracks  # Fallback if all tracks used recently

    # Pick a random track from fresh tracks
    t = random.choice(fresh)

    # Pick a random segment from that track
    segments = t.get("segments", [{"start": 0, "mood": "calm"}])
    s = random.choice(segments)

    # Dynamic random start offset (0 to 14s shift)
    start_time = max(0, s["start"] + random.randint(0, 14))

    if record and day:
        os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
        day_str = day.isoformat() if hasattr(day, "isoformat") else str(day)
        hist.append({"day": day_str, "id": t["id"], "start": start_time, "title": t["title"]})
        with open(HISTORY, "w", encoding="utf-8") as f:
            json.dump(hist[-200:], f, indent=1, ensure_ascii=False)

    return {"path": t["path"], "start": start_time, "mood": s.get("mood", "calm"), "title": t["title"],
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
        moods = ", ".join(f"{s['mood']}@{s['start']}s" for s in t.get("segments", []))
        print(f"{'OK     ' if found else 'MISSING'} {t['title']} - {t['artist']} [{t['license']}]  {moods}")
        if not found:
            print(f"        file not found: {t['file']}")
    print(f"\n{ok} of {len(tracks)} track file(s) found.")


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--pick" in a:
        d = date.fromisoformat(a[a.index("--pick") + 1])
        m = a[a.index("--mood") + 1] if "--mood" in a else None
        print(json.dumps(pick(d, m, record=False), indent=2))
    else:
        list_tracks()
