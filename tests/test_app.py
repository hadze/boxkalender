"""Öffnet die App in einem echten Browser in iPhone-Größe."""
import datetime as dt
import functools
import http.server
import json
import threading
import urllib.parse
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parent.parent / "docs"
SOON = (dt.date.today() + dt.timedelta(days=9)).isoformat()
BASE = {"start": SOON, "end": None, "time": "19:00", "kind": "Kampfabend", "venue": "Halle", "code": "", "source": "Web", "url": "https://example.org"}
DATA = {"updated": dt.datetime.now(dt.timezone.utc).isoformat(), "home": {"name": "Nürnberg", "lat": 49.454, "lon": 11.0775}, "status": {},
        "events": [dict(BASE, id="a", title="Nah <img src=x>", type="profi", city="Fürth", lat=49.4771, lon=10.9887),
                   dict(BASE, id="b", title="Fern", type="kampf", city="München", lat=48.1372, lon=11.5756),
                   dict(BASE, id="c", title="Sitzung", type="verband", city="Fürth", lat=49.4771, lon=10.9887)]}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture
def page():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(DOCS)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(viewport={"width": 375, "height": 740}, service_workers="block", locale="de-DE")
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/events.json", lambda r: r.fulfill(body=json.dumps(DATA), content_type="application/json"))
        page.goto(f"http://127.0.0.1:{server.server_port}/")
        page.wait_for_selector(".event")
        yield page
        assert not errors
        browser.close()
    server.shutdown()


def test_radius_und_filter(page):
    assert page.locator("#in .event").count() == 1
    assert page.locator("#in .event img").count() == 0  # HTML aus Terminen wird nicht ausgeführt
    assert page.locator("#out .event").count() == 1
    page.locator("#radius").fill("200")
    assert page.locator("#in .event").count() == 2
    page.get_by_role("button", name="Verband", exact=True).click()
    assert page.locator("#in .event").count() == 3


def test_details(page):
    page.locator("#in .event").first.click()
    assert page.locator("#sheet").is_visible()
    assert "BEGIN%3AVCALENDAR" in page.get_by_text("In meinen Kalender").get_attribute("href")
    page.get_by_text("Schließen").click()
    assert not page.locator("#sheet").is_visible()


def test_whatsapp(page):
    page.locator("#out .event").first.click()
    url = urllib.parse.urlparse(page.get_by_text("Per WhatsApp schicken").get_attribute("href"))
    text = urllib.parse.parse_qs(url.query)["text"][0]
    assert url.netloc == "wa.me" and "*Fern*" in text and "19:00 Uhr" in text and "Halle, München" in text
    assert "Gefunden im Boxkalender Franken: http" in text.splitlines()[-1]


def test_vereine(page):
    page.get_by_role("button", name="Vereine", exact=True).click()
    page.wait_for_selector("#clubs details")
    assert page.locator("#clubs details").count() == 7
    page.locator("#clubsearch").fill("regensburg")
    assert page.locator("#clubs .row-link").count() == 4
    page.locator("#clubsearch").fill("gibtsnicht")
    assert "Kein Verein" in page.locator("#clubs").inner_text()


def test_wunsch(page):
    page.evaluate("window.open = url => { window.opened = url }")
    page.get_by_role("button", name="Wunsch", exact=True).click()
    page.locator("#wishtext").fill("Zeig mir das Wetter & mehr")
    page.get_by_text("Weiter zu GitHub").click()
    url = page.evaluate("window.opened")
    assert "/issues/new?title=Wunsch%3A%20Zeig" in url and "%26%20mehr" in url


def test_hell_dunkel(page):
    farbe = lambda: page.evaluate("getComputedStyle(document.body).backgroundColor")
    hell, dunkel = "rgb(238, 241, 245)", "rgb(14, 19, 27)"
    waehle = lambda name: page.locator(f"#theme [data-theme-option={name}]").click()
    gewaehlt = lambda: page.locator("#theme [aria-pressed=true]").get_attribute("data-theme-option")
    page.emulate_media(color_scheme="dark")
    assert gewaehlt() == "auto" and farbe() == dunkel
    waehle("light")
    assert farbe() == hell
    page.reload()  # Auswahl bleibt erhalten
    assert gewaehlt() == "light" and farbe() == hell
    page.emulate_media(color_scheme="light")
    waehle("dark")
    assert farbe() == dunkel
    waehle("auto")
    assert farbe() == hell


def test_icons():
    html, manifest = (DOCS / "index.html").read_text("utf-8"), json.loads((DOCS / "manifest.json").read_text("utf-8"))
    assert "logo-180.png" in html and (DOCS / "logo-180.png").exists()
    assert all((DOCS / i["src"]).exists() for i in manifest["icons"])


def test_passt_aufs_iphone(page):
    for view in ("Termine", "Vereine", "Wunsch"):
        page.get_by_role("button", name=view, exact=True).click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), view
