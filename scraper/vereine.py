"""Prüft die Websites aller Vereine aus docs/vereine.json auf Termine.

Bezirksseite des Verbands -> Website des Vereins -> Seiten, die nach Terminen oder Boxen aussehen.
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


def words(name):
    skip = {"verein", "eingetragener", "von", "und", "der", "e", "v", "ev", "gegr", "turn", "sportverein", "in", "i", "d"}
    return {w for w in re.findall(r"[a-zäöüß]+|\d+", name.lower().replace("-", " ")) if w not in skip}


FREEMAIL = re.compile(r"^(gmail|googlemail|gmx|web|t-online|yahoo|hotmail|outlook|live|icloud|freenet|aol|arcor|online|mail|me|msn|kabelmail|vodafone|posteo|bnv-bamberg|boxen-babv)\.")


def websites(html):
    """Karten einer Bezirksseite: {Vereinsname: Website}. Fehlt die Website, zählt die Domain der Vereinsmail."""
    out = {}
    for strong in BeautifulSoup(html, "html.parser").find_all(["strong", "b", "h3", "h4"]):
        name = " ".join(strong.get_text(" ").split())
        card = strong.parent
        for _ in range(4):
            if card is None or card.find("a", href=True) or card.name in ("article", "main", "body"):
                break
            card = card.parent
        if not name or card is None or len(card.find_all(["strong", "b", "h3", "h4"])) > 3:
            continue
        found = None
        for a in card.find_all("a", href=True):
            url = urlparse(a["href"])
            if url.scheme in ("http", "https") and not re.search(r"boxen-babv|liga\.nu|google|facebook|instagram", url.netloc):
                found = a["href"]
                break
            if url.scheme == "mailto" and "@" in url.path:
                domain = url.path.split("@")[1].split("?")[0].strip().lower()
                if not FREEMAIL.match(domain):
                    found = found or f"https://{domain}/"
        out[name] = found
    return out


def match(club, cards):
    want = words(club)
    best = max(cards, key=lambda n: len(want & words(n)) / max(1, len(want | words(n))), default=None)
    return best if best and len(want & words(best)) / max(1, len(want | words(best))) >= 0.5 else None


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
    verband = Site(2.0)
    for region in dict.fromkeys(c["bezirk"] for c in clubs):
        cards = websites(verband.get(f"https://boxen-babv.de/bezirke-vereine/{region.lower()}")[0])
        mine = [c for c in clubs if c["bezirk"] == region]
        for c in mine:
            name = match(c["name"], cards)
            c["gelistet"], c["website"] = bool(name), cards.get(name)
        print(f"{region}: {len(cards)} Karten, {sum(c['gelistet'] for c in mine)}/{len(mine)} zugeordnet, "
              f"{sum(bool(c['website']) for c in mine)} mit Website. Ohne Zuordnung: {[c['name'] for c in mine if not c['gelistet']]}")
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda c: check(c, today), clubs))
    OUT.write_text(json.dumps({"stand": today.isoformat(), "vereine": results}, ensure_ascii=False, indent=1) + "\n", "utf-8")
    n = lambda f: sum(1 for r in results if f(r))
    print(f"{n(lambda r: r['website'])} Websites, {n(lambda r: r.get('fehler'))} nicht erreichbar, "
          f"{n(lambda r: r.get('terminseiten'))} mit Terminseite, {n(lambda r: r.get('daten'))} mit kommenden Daten")


if __name__ == "__main__":
    main()
