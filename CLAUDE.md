# Boxkalender Franken

Web-App für den iPhone-Homescreen mit Boxterminen rund um Nürnberg. Kein Build-Schritt, kein Framework.

- `docs/` ist die App und wird 1:1 auf GitHub Pages veröffentlicht (`index.html`, `style.css`, `app.js`, `sw.js`).
- `docs/events.json` und `data/found.json` entstehen automatisch. Nie von Hand ändern.
- `docs/vereine.json` ist die Vereinsliste des Bayerischen Boxverbands.
- `data/quellen.json` enthält Suchbegriffe und Seiten für die tägliche Websuche.
- `data/manual.json` enthält eigene Termine.
- `scraper/` holt die Termine (Python). `run.py` ist der Einstieg.
- Test: `python -m pytest -q`

## Regeln

- Oberfläche auf Deutsch, kurz und mit du.
- Muss auf 375 px Breite funktionieren, hell und dunkel. Tippflächen mindestens 40 px hoch.
- Keine externen Skripte, Schriften, Tracker oder Zugangsdaten.
- Texte aus Terminen immer durch `esc()` schicken.
- Kleinste Änderung, die den Wunsch erfüllt. Bestehende Funktionen und den Tab "Wunsch" erhalten.
- Bestehende Tests nicht abschwächen oder löschen, außer der Wunsch ändert genau dieses Verhalten.
