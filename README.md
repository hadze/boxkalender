# Boxkalender Franken

Boxtermine rund um Nürnberg als App für den iPhone-Homescreen.

## Einrichten

1. Öffentliches Repo `boxkalender` anlegen und alle Dateien hochladen (auch den Ordner `.github`).
2. **Settings > Pages > Source**: "GitHub Actions" auswählen.
3. Am Rechner mit Claude Code `claude setup-token` ausführen. Den Token unter
   **Settings > Secrets and variables > Actions** als `CLAUDE_CODE_OAUTH_TOKEN` speichern.
   Nie in eine Datei oder einen Chat kopieren.
4. **Actions > Termine aktualisieren > Run workflow** starten.
5. `https://DEIN-NAME.github.io/boxkalender/` in Safari öffnen, dann Teilen > Zum Home-Bildschirm.

Ohne Schritt 3 laufen App und Verbandstermine trotzdem. Es fehlen dann Websuche und Wünsche.

## Was automatisch passiert

- **Jeden Morgen:** Termine vom Bayerischen Boxverband holen, Claude sucht im Web nach weiteren, App wird neu veröffentlicht.
- **Bei einem Wunsch:** Im Tab "Wunsch" schreiben oder einsprechen, auf GitHub absenden. Claude baut, die Tests laufen,
  die neue Version geht live und das Issue wird geschlossen. Schlägt etwas fehl, bleibt die alte Version online.
- Nur Issues vom Besitzer des Repos lösen einen Umbau aus. Issues von anderen werden automatisch geschlossen und gesperrt.

## Wo gesucht wird

`data/quellen.json` enthält Suchbegriffe und Seiten für die Websuche. Einfach Zeilen ergänzen oder löschen.

## Eigene Termine

In `data/manual.json` eintragen, zum Beispiel für Sparring von Instagram:

```json
[{"title": "Offenes Sparring", "start": "2027-01-17", "time": "14:00", "type": "sparring",
  "kind": "Sparring", "venue": "Boxzentrum", "city": "Nürnberg", "url": "https://www.instagram.com/mixfight.gym/"}]
```

## Zurückdrehen

Gefällt dir ein eingebauter Wunsch nicht: neuen Wunsch schreiben ("mach den letzten Wunsch rückgängig")
oder den Commit auf GitHub zurücksetzen und "Veröffentlichen" starten.
