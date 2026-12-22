import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scraper"))
import babv
import geo
import run

HTML = (ROOT / "tests" / "babv.html").read_text("utf-8")


def test_babv():
    events = {e["title"]: e for e in babv.parse(HTML)}
    assert len(events) == 28
    e = events["Franken Meisterschaft 2027"]
    assert (e["start"], e["end"], e["time"], e["type"], e["city"]) == ("2027-04-10", "2027-04-11", "12:00", "kampf", "Eichstätt")
    e = events["Bezirkstag MFR 2027"]
    assert (e["end"], e["type"], e["venue"], e["code"]) == (None, "verband", "Pizzeria Paparazzi", "27-BABV-Tagung 20")
    assert events["Grundlagen-Lehrgang 1"]["time"] is None
    assert events["C-Trainer Fortbildung 01 2027"]["type"] == "trainer"


def setup_run(tmp_path, monkeypatch, fresh, manual=()):
    for name in ("OUT", "FOUND", "FRESH", "MANUAL"):
        monkeypatch.setattr(run, name, tmp_path / f"{name}.json")
    run.FRESH.write_text(json.dumps(fresh))
    run.MANUAL.write_text(json.dumps(list(manual)))
    monkeypatch.setattr(babv, "fetch", lambda: babv.parse(HTML))
    monkeypatch.setattr(geo, "save", lambda: None)
    monkeypatch.setattr(geo, "ask_osm", lambda q: [52.52, 13.405] if q == "Berlin" else None)


def test_tageslauf(tmp_path, monkeypatch):
    web = dict(type="profi", kind="Kampfabend", city="Nürnberg", url="https://example.org")
    setup_run(tmp_path, monkeypatch, [
        dict(web, title="Fight Night", start="2027-02-20", time="19:00"),
        dict(web, title="Alt", start="2025-01-01"),
        dict(web, title="Kaputtes Datum", start="bald"),
        dict(web, title="Böser Link", start="2027-02-21", url="javascript:alert(1)"),
        dict(web, title="Zu weit weg", start="2027-02-22", city="Berlin"),
        dict(web, title="Franken Meisterschaft", start="2027-04-10", city="Eichstätt"),
    ], [dict(title="Sparring", start="2027-01-17", type="sparring", city="Fürth")])
    run.main("2026-12-22")
    data = json.loads(run.OUT.read_text())
    assert len(data["events"]) == 30
    assert {e["title"] for e in data["events"] if e["source"] != "BABV"} == {"Fight Night", "Sparring"}
    # Web-Funde bleiben erhalten, wenn die Suche am nächsten Tag ausfällt
    run.FRESH.unlink()
    run.main("2026-12-23")
    assert "Fight Night" in run.OUT.read_text()


def test_verband_nicht_erreichbar(tmp_path, monkeypatch):
    setup_run(tmp_path, monkeypatch, [])
    run.main("2026-12-22")

    def kaputt():
        raise OSError("offline")
    monkeypatch.setattr(babv, "fetch", kaputt)
    run.main("2026-12-23")
    data = json.loads(run.OUT.read_text())
    assert len(data["events"]) == 28 and data["status"]["babv"]["ok"] is False


def test_zweiter_versuch(monkeypatch):
    class Antwort:
        def __init__(self, text):
            self.text = text

        def raise_for_status(self):
            pass
    antworten = [Antwort("<title>Wartung</title>"), Antwort(HTML)]
    monkeypatch.setattr(babv.requests, "get", lambda *a, **k: antworten.pop(0))
    assert len(babv.fetch(pause=0)) == 28


def test_vereinsseiten():
    import datetime as dt
    import vereine
    karten = vereine.websites('''<div class="card"><strong>BC Muster</strong><br><a href="mailto:x@gmx.de">x</a> <a href="http://www.bc-muster.de">www</a></div>
      <div class="card"><strong>TV 1860 Beispiel</strong><br><a href="mailto:info@tv-beispiel.de">m</a></div>
      <div class="card"><strong>SV Ohne</strong><br><a href="mailto:y@web.de">y</a></div>''')
    assert karten == {"BC Muster": "http://www.bc-muster.de", "TV 1860 Beispiel": "https://tv-beispiel.de/", "SV Ohne": None}
    assert vereine.match("Turnverein 1860 Beispiel e.V.", karten) == "TV 1860 Beispiel"
    text = "Boxabend am 12.03.2027 Info 0911 1234567, alt 01.02.2020 und Sparring 5. Juni 2027"
    hits = vereine.dates(text, dt.date(2026, 12, 23))
    assert list(hits) == ["2027-03-12", "2027-06-05"] and "1234567" not in hits["2027-03-12"]
