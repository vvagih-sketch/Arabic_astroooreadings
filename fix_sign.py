import json
import sys
import os
from writer import generate_reading, day_facts, recent_openings

if len(sys.argv) < 3:
    sys.exit("Usage: python fix_sign.py YYYY-MM-DD Leo")

day = sys.argv[1]
sign = sys.argv[2].capitalize()
path = os.path.join("output", f"readings_{day}.json")

if not os.path.exists(path):
    sys.exit(f"File not found: {path}")

with open(path, "r", encoding="utf-8-sig") as f:
    data = json.load(f)

facts = data["facts"]
print(f"Regenerating {sign}...")

# Try to generate a new reading just for this sign
r = generate_reading(sign, facts, recent_openings(sign), set(), [], today=[])

if r["fallback"]:
    print(f"❌ AI still failed for {sign}. You will need to edit the JSON manually.")
else:
    data["readings"][sign] = r
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"✅ Successfully fixed {sign}!")
    print(f"Reading: {r['reading']}")