"""Liest die Terminliste des Bayerischen Boxverbands (boxen-babv.de/termine).

Die Seite hat keine API. Gelesen wird der sichtbare Text, das übersteht auch
ein neues Design. Ein Termin sieht so aus:

    Kategorie: Leistungssport
    Kursnummer: 27-BABV/NWVBCK
    NWV Kaufbeuren              <- Titel
    Nachwuchsveranstaltung      <- Art
    Turnhalle                   <- Halle (kann fehlen)
    Kaufbeuren                  <- Ort
    (Schwaben / Bayern)
    Beginn: 14.02.2027, 11:00 Uhr
    Ende: 14.02.2027, 16:00 Uhr
"""
import re
import time

import requests
from bs4 import BeautifulSoup

URL = "https://boxen-babv.de/termine"
AGENT = {"User-Agent": "Boxkalender-Franken/2.0 (privates Hobbyprojekt)"}
DATE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})(?:,?\s*(\d{2}:\d{2}))?")
LABEL = re.compile(r"\s*(Kategorie:|Kursnummer:|Beginn:|Ende:|Freie Plätze:)")


def classify(title, kind):
    t = f"{title} {kind}".lower()
    rules = [
        ("verband", ("sitzung", "tagung", "bezirkstag", "verbandstag")),
        ("trainer", ("trainerausbildung", "trainerfortbildung", "c-tr", "kampfrichter")),
        ("lehrgang", ("lehrgang", "trainingslager")),
        ("kampf", ("nachwuchs", "vergleichskampf", "meisterschaft", "turnier", "dm / wm", "-dm", "pokal", "liga")),
    ]
    for typ, words in rules:
        if any(w in t for w in words):
            return typ
    return "sonstiges"


def lines_from(html):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = LABEL.sub(r"\n\1", soup.get_text("\n"))
    out = []
    for line in (" ".join(l.split()) for l in text.splitlines()):
        if not line:
            continue
        # "Beginn:" und Wert können in zwei HTML-Elementen stecken
        if out and out[-1] in ("Kategorie:", "Kursnummer:", "Beginn:", "Ende:") and not LABEL.match(line):
            out[-1] += " " + line
        else:
            out.append(line)
    return out


def parse(html):
    blocks, block = [], None
    for line in lines_from(html):
        if line.startswith("Kategorie:"):
            block = {"text": []}
            blocks.append(block)
        elif block is None:
            continue
        elif line.startswith("Kursnummer:"):
            block["code"] = line[11:].strip()
        elif line.startswith("Beginn:"):
            block["start"] = DATE.search(line)
        elif line.startswith("Ende:"):
            block["end"] = DATE.search(line)
        elif not block.get("start") and not line.startswith("Freie Plätze"):
            block["text"].append(line)

    events = []
    for b in blocks:
        if not b.get("start") or len(b["text"]) < 2:
            continue
        title, kind, *places = b["text"]
        title = title.replace("_", " ")
        places = [p for p in places if not re.match(r"^\(.*/.*\)$", p)]
        online = any(p.lower() == "online" for p in places)
        d, m, y, time = b["start"].groups()
        start, end = f"{y}-{m}-{d}", None
        if b.get("end"):
            d2, m2, y2, _ = b["end"].groups()
            end = f"{y2}-{m2}-{d2}"
        events.append({
            "id": f"babv:{b.get('code') or title}:{start}",
            "start": start,
            "end": end if end and end > start else None,
            "time": None if time == "00:00" else time,
            "title": title,
            "kind": kind,
            "type": classify(title, kind),
            "venue": places[0] if places else "",
            "city": "" if online or not places else places[-1],
            "code": b.get("code", ""),
            "source": "BABV",
            "url": URL,
        })
    return events


def fetch(tries=3, pause=30):
    """Die Seite liefert manchmal eine Antwort ohne Termine, deshalb mehrere Versuche."""
    for n in range(1, tries + 1):
        try:
            r = requests.get(URL, headers=AGENT, timeout=30)
            r.raise_for_status()
            events = parse(r.text)
            if events:
                return events
            title = BeautifulSoup(r.text, "html.parser").title
            problem = f"keine Termine in der Antwort ({len(r.text)} Zeichen, Titel: {title.get_text(strip=True) if title else 'fehlt'})"
        except requests.RequestException as e:
            problem = str(e)
        print(f"  Versuch {n}: {problem}")
        if n < tries:
            time.sleep(pause)
    raise RuntimeError(problem)
