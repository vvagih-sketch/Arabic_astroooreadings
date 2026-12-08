"""
astro.py - daily astrology facts computed with Skyfield (no LLM, no guessing).

Install:   pip install skyfield
Run:       python astro.py 2026-11-30        (prints JSON for that date)
           python astro.py                   (uses today)
First run downloads de421.bsp (~17 MB) and caches it next to the script.

All positions are TROPICAL ecliptic longitudes (the zodiac used by Western
astrology), computed for 12:00 UTC unless noted.
"""
import json
import sys
from datetime import date, datetime, timedelta, timezone

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
         "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
ELEMENT = {"Aries": "fire", "Leo": "fire", "Sagittarius": "fire",
           "Taurus": "earth", "Virgo": "earth", "Capricorn": "earth",
           "Gemini": "air", "Libra": "air", "Aquarius": "air",
           "Cancer": "water", "Scorpio": "water", "Pisces": "water"}

# display name -> name in the DE421 ephemeris
BODIES = {"Sun": "sun", "Moon": "moon", "Mercury": "mercury", "Venus": "venus",
          "Mars": "mars barycenter", "Jupiter": "jupiter barycenter",
          "Saturn": "saturn barycenter", "Uranus": "uranus barycenter",
          "Neptune": "neptune barycenter", "Pluto": "pluto barycenter"}
RETROGRADE_CAPABLE = ["Mercury", "Venus", "Mars", "Jupiter", "Saturn",
                      "Uranus", "Neptune", "Pluto"]

ASPECTS = [(0, "conjunct"), (60, "sextile"), (90, "square"),
           (120, "trine"), (180, "opposite")]
SLOW = {"Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"}   # aspects between two of these last months
PHASES = ["New Moon", "Waxing Crescent", "First Quarter", "Waxing Gibbous",
          "Full Moon", "Waning Gibbous", "Last Quarter", "Waning Crescent"]

HOUSE_TOPIC = {
    1: "your self-image and personal initiative",
    2: "your resources and sense of worth",
    3: "daily communication and nearby connections",
    4: "home and emotional foundations",
    5: "creativity, play and romance",
    6: "routines and daily work",
    7: "close partnerships",
    8: "shared commitments and deep trust",
    9: "learning, belief and long horizons",
    10: "public role and long-term goals",
    11: "friends, groups and hopes",
    12: "rest, solitude and the inner life"
}


def house_for(sign, planet_sign):
    return (SIGNS.index(planet_sign) - SIGNS.index(sign)) % 12 + 1


# ---------- pure helpers (no Skyfield needed, easy to test) ----------
def sign_of(lon):
    return SIGNS[int(lon % 360 // 30)]


def degree_in_sign(lon):
    return int(lon % 30)


def phase_name(deg):
    return PHASES[int(((deg + 22.5) % 360) // 45)]


def is_retrograde(lon_before, lon_after):
    """Longitude decreasing over the window = retrograde."""
    return ((lon_after - lon_before + 180) % 360 - 180) < 0


def find_aspects(longs, max_results=6):
    """longs: {'Venus': 213.4, ...}. Returns tightest aspects first."""
    names, found = list(longs), []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            if a in SLOW and b in SLOW:
                continue                      # not daily news
            sep = abs(longs[a] - longs[b]) % 360
            sep = min(sep, 360 - sep)
            orb_limit = 3.0 if "Moon" in (a, b) else 4.0
            for angle, label in ASPECTS:
                orb = abs(sep - angle)
                if orb <= orb_limit:
                    found.append({"text": f"{a} {label} {b}", "orb": round(orb, 2),
                                  "exact": orb <= 1.0})
    found.sort(key=lambda x: x["orb"])
    return found[:max_results]


# ---------- Skyfield part ----------
class Sky:
    def __init__(self):
        from skyfield.api import load
        from skyfield import almanac
        self._almanac = almanac
        self.ts = load.timescale()
        self.eph = load("de421.bsp")
        self.earth = self.eph["earth"]

    def t(self, d, hours=0.0):
        dt = datetime(d.year, d.month, d.day, tzinfo=timezone.utc) + timedelta(hours=hours)
        return self.ts.from_datetime(dt)

    def lon(self, name, t):
        body = self.eph[BODIES[name]]
        return self.earth.at(t).observe(body).apparent().ecliptic_latlon()[1].degrees

    def moon_phase_deg(self, t):
        return float(self._almanac.moon_phase(self.eph, t).degrees)

    def retro_set(self, d):
        """Planets retrograde on date d (compares 00:00 to 24:00 UTC)."""
        t0, t1 = self.t(d, 0), self.t(d, 24)
        return {n for n in RETROGRADE_CAPABLE
                if is_retrograde(self.lon(n, t0), self.lon(n, t1))}


_sky = None


def day_facts(d):
    """All facts for date d (a datetime.date) as a JSON-friendly dict."""
    global _sky
    if _sky is None:
        _sky = Sky()
    s = _sky
    noon, start, end = s.t(d, 12), s.t(d, 0), s.t(d, 24)

    longs = {n: float(s.lon(n, noon)) for n in BODIES}
    placements = {n: {"sign": sign_of(v), "degree": degree_in_sign(v)}
                  for n, v in longs.items()}

    retro_today = s.retro_set(d)
    retro_yday = s.retro_set(d - timedelta(days=1))

    p0, p1 = s.moon_phase_deg(start), s.moon_phase_deg(end)
    p_noon = s.moon_phase_deg(noon)

    sun0, sun1 = s.lon("Sun", start), s.lon("Sun", end)
    moon0, moon1 = s.lon("Moon", start), s.lon("Moon", end)

    planet_signs = {n: p["sign"] for n, p in placements.items()}
    personal = {}
    for sign in SIGNS:
        sign_themes = []
        for planet in ("Moon", "Sun", "Mercury", "Venus", "Mars"):
            if planet in planet_signs:
                h = house_for(sign, planet_signs[planet])
                sign_themes.append((planet, h, f"{planet} moves through your {h}th house of {HOUSE_TOPIC[h]}"))
        personal[sign] = sign_themes

    return {
        "date": d.isoformat(),
        "placements": placements,
        "moon_sign": placements["Moon"]["sign"],
        "moon_element": ELEMENT[placements["Moon"]["sign"]],
        "moon_phase": phase_name(p_noon),
        "moon_phase_degrees": round(p_noon, 1),
        "new_moon_today": p1 < p0,                      # wrapped past 360 -> 0
        "full_moon_today": p0 < 180 <= p1,
        "moon_sign_changed": sign_of(moon0) != sign_of(moon1),
        "sun_sign_changed": sign_of(sun0) != sign_of(sun1),
        "retrograde": sorted(retro_today),
        "retro_started": sorted(retro_today - retro_yday),
        "retro_ended": sorted(retro_yday - retro_today),
        "aspects": find_aspects(longs),
        "personal": personal,
    }


def week_facts(start, days=7):
    return [day_facts(start + timedelta(days=i)) for i in range(days)]


if __name__ == "__main__":
    d = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    print(json.dumps(day_facts(d), indent=2))
