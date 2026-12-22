"""Tageslauf: BABV + Websuche-Funde + eigene Termine -> docs/events.json

Aufruf:  python scraper/run.py
"""
import datetime as dt
import json
import re
from pathlib import Path

import babv
import geo

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "events.json"
FOUND = ROOT / "data" / "found.json"    # gemerkte Funde aus der Websuche
FRESH = ROOT / "data" / "fresh.json"    # frische Funde von heute (nur im Tageslauf da)
MANUAL = ROOT / "data" / "manual.json"  # deine eigenen Termine
WEB_MAX_KM = 250
TYPES = {"kampf", "profi", "sparring", "seminar", "lehrgang", "trainer", "verband", "sonstiges"}


def load(path, default):
    try:
        return json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return default


def words(s):
    return set(re.findall(r"[a-z0-9äöüß]+", (s or "").lower()))


def same(a, b):
    """Gleicher Tag, gleicher Ort, ähnlicher Titel."""
    if a["start"] != b["start"]:
        return False
    if a.get("city") and b.get("city") and not words(a["city"]) & words(b["city"]):
        return False
    x, y = words(a["title"]), words(b["title"])
    return bool(x and y) and len(x & y) / min(len(x), len(y)) >= 0.5


def clean(e, source):
    """Prüft einen Termin aus Websuche oder manual.json. Kaputtes fliegt raus."""
    try:
        start = dt.date.fromisoformat(e["start"]).isoformat()
        end = dt.date.fromisoformat(e["end"]).isoformat() if e.get("end") else None
        title = str(e["title"]).strip()[:120]
    except (KeyError, TypeError, ValueError):
        return None
    url = str(e.get("url") or "")
    if not title or (url and not url.startswith(("https://", "http://"))) or (source == "Web" and not url):
        return None
    t = str(e.get("time") or "")
    return {
        "id": f"{source.lower()}:{start}:{title.lower()[:40]}",
        "start": start, "end": end if end and end > start else None,
        "time": t if re.fullmatch(r"\d{2}:\d{2}", t) else None,
        "title": title, "kind": str(e.get("kind") or "")[:80],
        "type": e.get("type") if e.get("type") in TYPES else "sonstiges",
        "venue": str(e.get("venue") or "")[:80], "city": str(e.get("city") or "")[:60],
        "code": "", "source": source, "url": url,
    }


def main(today=None):
    today = today or dt.date.today().isoformat()
    upcoming = lambda e: (e.get("end") or e["start"]) >= today
    status = {}

    try:
        events = babv.fetch()
        status["babv"] = {"ok": True}
    except Exception as e:
        print(f"BABV fehlgeschlagen, nehme den letzten Stand: {e}")
        events = [e for e in load(OUT, {}).get("events", []) if e["source"] == "BABV"]
        status["babv"] = {"ok": False}

    fresh = load(FRESH, None)
    status["web"] = {"ok": isinstance(fresh, list)}
    found = [e for e in load(FOUND, []) if upcoming(e)]
    for e in filter(None, (clean(x, "Web") for x in (fresh if isinstance(fresh, list) else []))):
        if upcoming(e) and not any(same(e, f) for f in found):
            found.append(e)
    FOUND.write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", "utf-8")

    manual = list(filter(None, (clean(x, "Eigene") for x in load(MANUAL, []))))
    for e in manual + found:  # Vorrang: BABV, dann eigene, dann Web
        if not any(same(e, x) for x in events):
            events.append(e)

    out = []
    for e in filter(upcoming, events):
        pos = geo.lookup(e["city"], e["venue"])
        e["lat"], e["lon"] = pos or (None, None)
        if e["source"] == "Web" and pos and geo.km(*pos) > WEB_MAX_KM:
            continue
        out.append(e)
    geo.save()

    out.sort(key=lambda e: (e["start"], e["time"] or ""))
    OUT.write_text(json.dumps({
        "updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
        "home": geo.HOME, "status": status, "events": out,
    }, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"{len(out)} Termine geschrieben")


if __name__ == "__main__":
    main()
