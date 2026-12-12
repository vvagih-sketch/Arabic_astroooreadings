"""
music.py - picks a licensed track + start time for each Reel and builds the credit line.
"""
import json
import os
import random
import sys
import tempfile
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
TRACKS = os.path.join(HERE, "tracks.json")
HISTORY = os.path.join(HERE, "output", "music_history.json")
REQUIRED = ["id", "file", "title", "artist", "source_url", "license", "license_url", "segments"]

FORMAT_MOOD = {"cosmic_weather": "calm", "moon_mood": "calm", "theme_forecast": "tender",
               "top3": "uplifting", "spotlight": "uplifting", "send_friend": "uplifting",
               "event_alert": "dramatic"}

MIN_GAP = 15
JITTER = 20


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


def _history(path=None):
    path = path or HISTORY
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8-sig") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except Exception:
            return []
    return []


def _pick_start(segments, used_starts):
    cands = []
    for s in segments:
        base = int(s["start"])
        for _ in range(20):
            c = max(0, base + random.randint(0, JITTER))
            if all(abs(c - u) >= MIN_GAP for u in used_starts):
                cands.append((s, c))
                break
    if cands:
        return random.choice(cands)
    best = None
    for s in segments:
        base = int(s["start"])
        for o in range(JITTER + 1):
            c = max(0, base + o)
            dist = min((abs(c - u) for u in used_starts), default=10**9)
            if best is None or dist > best[0]:
                best = (dist, s, c)
    return best[1], best[2]


def pick(day=None, mood=None, avoid_days=10, record=True, history_path=None):
    hp = history_path or HISTORY
    tracks = [t for t in load_tracks() if os.path.exists(t["path"])]
    if not tracks:
        raise FileNotFoundError("No audio files found. Put mp3 files in audio folder.")

    if day is None:
        day = date.today()
    elif not hasattr(day, "isoformat"):
        day = date.fromisoformat(str(day))
    day_str = day.isoformat()

    hist = _history(hp)
    cutoff = day - timedelta(days=avoid_days)

    last_used = {}
    recent_starts = {}
    for h in hist:
        try:
            hd = date.fromisoformat(h["day"])
        except (KeyError, TypeError, ValueError):
            continue
        if hd >= cutoff:
            recent_starts.setdefault(h["id"], []).append(int(h.get("start", 0)))
        if hd > last_used.get(h["id"], date.min):
            last_used[h["id"]] = hd

    fresh = [t for t in tracks if last_used.get(t["id"], date.min) <= cutoff]
    if fresh:
        t = random.choice(fresh)
    else:
        oldest = min(last_used.get(t["id"], date.min) for t in tracks)
        t = random.choice([x for x in tracks if last_used.get(x["id"], date.min) == oldest])

    segments = t.get("segments") or [{"start": 0, "mood": "calm"}]
    if mood:
        matching = [s for s in segments if s.get("mood") == mood]
        if matching:
            segments = matching

    s, start_time = _pick_start(segments, recent_starts.get(t["id"], []))

    if record:
        os.makedirs(os.path.dirname(hp), exist_ok=True)
        hist.append({"day": day_str, "id": t["id"], "start": start_time, "title": t["title"]})
        with open(hp, "w", encoding="utf-8") as f:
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


def diagnose(n=12):
    tracks = load_tracks()
    ok = [t for t in tracks if os.path.exists(t["path"])]
    print("Track files:")
    for t in tracks:
        present = os.path.exists(t["path"])
        segs = ", ".join(f"{s['start']}s/{s['mood']}" for s in t["segments"])
        print(f"  {'OK     ' if present else 'MISSING'} {t['id']}: {t['file']}  [{segs}]")
    print(f"\n{len(ok)} of {len(tracks)} file(s) present")
    if not ok:
        print("\n=> No audio files found.")
        return
    hist = _history()
    print(f"\nHistory file: {HISTORY}")
    print(f"  entries: {len(hist)}" + ("" if hist else "   <-- EMPTY"))
    tmp = os.path.join(tempfile.gettempdir(), "music_sim.json")
    if os.path.exists(tmp):
        os.remove(tmp)
    print(f"\nSimulated {n} picks:")
    starts = []
    for i in range(n):
        r = pick(day=date.today() + timedelta(days=i), record=True, history_path=tmp)
        starts.append(r["start"])
        print(f"  {i+1:2d}. {r['title'][:38]:38s} start={r['start']:4d}s  {r['mood']}")
    os.remove(tmp)
    uniq = len(set(starts))
    print(f"\n{uniq} distinct start time(s) across {n} picks.")


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--diagnose" in a:
        diagnose()
    elif "--pick" in a:
        i = a.index("--pick")
        d = date.fromisoformat(a[i + 1]) if i + 1 < len(a) else date.today()
        m = a[a.index("--mood") + 1] if "--mood" in a else None
        print(json.dumps(pick(d, m, record=False), indent=2))
    else:
        list_tracks()