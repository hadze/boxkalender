"""Ortsnamen zu Koordinaten. Bekannte Orte stehen in data/orte.json, neue werden
einmalig bei OpenStreetMap nachgeschlagen und dort gespeichert."""
import json
import math
import re
import time
from pathlib import Path

import requests

HOME = {"name": "Nürnberg", "lat": 49.4540, "lon": 11.0775}
FILE = Path(__file__).resolve().parent.parent / "data" / "orte.json"
places = json.loads(FILE.read_text("utf-8"))


def km(lat, lon):
    r = math.radians
    h = (math.sin(r(lat - HOME["lat"]) / 2) ** 2
         + math.cos(r(HOME["lat"])) * math.cos(r(lat)) * math.sin(r(lon - HOME["lon"]) / 2) ** 2)
    return round(2 * 6371 * math.asin(math.sqrt(h)))


def ask_osm(query):
    time.sleep(1.1)  # OpenStreetMap erlaubt 1 Anfrage pro Sekunde
    r = requests.get("https://nominatim.openstreetmap.org/search",
                     params={"q": query, "countrycodes": "de,at,ch", "format": "json", "limit": 1},
                     headers={"User-Agent": "Boxkalender-Franken/2.0 (privates Hobbyprojekt)"}, timeout=20)
    r.raise_for_status()
    hit = r.json()
    return [round(float(hit[0]["lat"]), 4), round(float(hit[0]["lon"]), 4)] if hit else None


def lookup(city, venue=""):
    if not city:
        return None
    key = city.strip().lower()
    if key in places:
        return places[key]
    # "BC Weißenburg" oder "Sportschule Oberhaching" enthält einen bekannten Ort
    for name in sorted(places, key=len, reverse=True):
        if places[name] and re.search(rf"\b{re.escape(name)}\b", f"{city} {venue}".lower()):
            return places[name]
    try:
        places[key] = ask_osm(city)
    except Exception as e:
        print(f"  Ort nicht gefunden ({city}): {e}")
        return None
    return places[key]


def save():
    FILE.write_text(json.dumps(places, ensure_ascii=False, indent=1, sort_keys=True) + "\n", "utf-8")
