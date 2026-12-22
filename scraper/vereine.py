"""Prüft die Websites aller Vereine aus docs/vereine.json auf Termine.

data/vereine-adressen.json (mögliche Adressen) -> passende Website -> Seiten, die nach Terminen oder Boxen aussehen.
Ergebnis: data/vereine-check.json. Gespeichert werden nur Website, gefundene Seiten und
Textstellen mit kommenden Daten, keine Kontaktdaten. robots.txt wird beachtet.
"""
import datetime as dt
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "vereine-check.json"
AGENT = "Boxkalender-Franken/2.0 (privates Hobbyprojekt)"
MONTHS = "januar februar märz april mai juni juli august september oktober november dezember".split()
NUM = re.compile(r"\b(\d{1,2})\.\s?(\d{1,2})\.\s?(20\d{2})\b")
WORD = re.compile(r"\b(\d{1,2})\.\s?(" + "|".join(MONTHS) + r")\s+(20\d{2})\b", re.I)
EVENTS = re.compile(r"termin|veranstalt|kalender|event|wettkampf|wettkämpf|kampftag|boxabend|boxnacht", re.I)
BOX = re.compile(r"\bbox|boxen|boxsport|faustkampf|sparring", re.I)
PRIVATE = re.compile(r"\S+@\S+|(?:\+49|\b0)[\d\s/()-]{6,}\d")
MAX_PAGES = 6


def dates(text, today):
    """Kommende Daten mit etwas Text drumherum."""
    out = {}
    for rx in (NUM, WORD):
        for m in rx.finditer(text):
            d, mon, y = m.groups()
            try:
                day = dt.date(int(y), int(mon) if mon.isdigit() else MONTHS.index(mon.lower()) + 1, int(d))
            except ValueError:
                continue
            if today <= day <= today + dt.timedelta(days=500):
                out.setdefault(day.isoformat(), PRIVATE.sub("…", text[max(0, m.start() - 90):m.end() + 140]).strip())
    return out


def fits(html, hints):
    """Gehört die Seite zum Verein? Merkmal und Sportbezug müssen im Text stehen."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ") if soup.title else ""
    text = f"{title} {soup.get_text(' ')}".lower()
    return any(h.lower() in text for h in hints) and bool(re.search(r"verein|abteilung|training|mitglied", text)) \
        and not re.search(r"domain (?:steht|is|kaufen|parking)|diese domain", text)


def find_website(entry):
    for host in entry["adressen"]:
        for prefix in ("https://www.", "https://", "http://www."):
            if prefix.endswith("www.") and host.count(".") > 1:
                continue
            try:
                html, final = Site(0).get(prefix + host + "/")
            except (requests.RequestException, PermissionError, UnicodeError):
                continue
            if html and fits(html, entry["merkmal"]):
                return final
            break
    return None


class Site:
    def __init__(self, pause):
        self.s = requests.Session()
        self.s.headers["User-Agent"] = AGENT
        self.pause, self.robots = pause, {}

    def allowed(self, url):
        base = "{0.scheme}://{0.netloc}".format(urlparse(url))
        if base not in self.robots:
            rp = RobotFileParser()
            try:
                r = self.s.get(base + "/robots.txt", timeout=12)
                rp.parse(r.text.splitlines() if r.ok else [])
            except requests.RequestException:
                rp.parse([])
            self.robots[base] = rp
        return self.robots[base].can_fetch(AGENT, url)

    def get(self, url):
        if not self.allowed(url):
            raise PermissionError("robots.txt erlaubt es nicht")
        time.sleep(self.pause)
        r = self.s.get(url, timeout=20)
        r.raise_for_status()
        if "html" not in r.headers.get("content-type", ""):
            return None, r.url
        if "charset" not in r.headers.get("content-type", "").lower():
            r.encoding = r.apparent_encoding
        return r.text, r.url


def same_host(a, b):
    strip = lambda u: urlparse(u).netloc.lower().removeprefix("www.")
    return strip(a) == strip(b)


def rank(url, text):
    s = f"{url} {text}"
    return 2 * bool(BOX.search(s)) + 3 * bool(EVENTS.search(s))


def check(club, today):
    res = {"name": club["name"], "bezirk": club["bezirk"], "website": club.get("website")}
    if not res["website"]:
        return res
    site, queue, done, hits, pages = Site(0.7), [(9, res["website"])], set(), {}, []
    try:
        while queue and len(done) < MAX_PAGES:
            queue.sort(key=lambda x: -x[0])
            _, url = queue.pop(0)
            if url in done:
                continue
            done.add(url)
            try:
                html, final = site.get(url)
            except (requests.RequestException, PermissionError) as e:
                if len(done) == 1:
                    raise
                continue
            if not html:
                continue
            soup = BeautifulSoup(html, "html.parser")
            for a in soup.find_all("a", href=True):
                link = urldefrag(urljoin(final, a["href"]))[0]
                label = " ".join(a.get_text(" ").split())[:80]
                score = rank(link, label)
                if score and link.startswith("http") and same_host(link, final) and link not in done \
                        and not re.search(r"\.(pdf|jpe?g|png|docx?|ics)$", link, re.I) and all(link != q[1] for q in queue):
                    queue.append((score, link))
            title = soup.title.get_text(" ", strip=True) if soup.title else ""
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            text = " ".join(soup.get_text(" ").split())
            if EVENTS.search(f"{final} {title}"):
                pages.append(final)
            for day, snippet in dates(text, today).items():
                if BOX.search(f"{snippet} {final} {title} {club['name']}"):
                    hits.setdefault(day, {"text": snippet, "url": final})
    except Exception as e:
        res["fehler"] = str(e)[:160]
    res["terminseiten"] = pages
    res["daten"] = [dict(datum=d, **h) for d, h in sorted(hits.items())][:40]
    return res


def main():
    today = dt.date.today()
    clubs = json.loads((ROOT / "docs" / "vereine.json").read_text("utf-8"))["vereine"]
    known = json.loads((ROOT / "data" / "vereine-adressen.json").read_text("utf-8"))
    entries = [known.get(c["url"].rsplit("=", 1)[1], {"adressen": [], "merkmal": []}) for c in clubs]
    with ThreadPoolExecutor(12) as pool:
        for c, url in zip(clubs, pool.map(find_website, entries)):
            c["website"] = url
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda c: check(c, today), clubs))
    OUT.write_text(json.dumps({"stand": today.isoformat(), "vereine": results}, ensure_ascii=False, indent=1) + "\n", "utf-8")
    n = lambda f: sum(1 for r in results if f(r))
    print(f"{n(lambda r: r['website'])} Websites, {n(lambda r: r.get('fehler'))} nicht erreichbar, "
          f"{n(lambda r: r.get('terminseiten'))} mit Terminseite, {n(lambda r: r.get('daten'))} mit kommenden Daten")


if __name__ == "__main__":
    main()
