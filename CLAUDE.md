# Projekt
Alexa-Skill „KI-Modus“: Fragen per Sprache an einen KI-Agenten in Home Assistant.
Besteht aus der HA-Integration `custom_components/alexa_ki` (Endpunkt, Signaturprüfung)
und dem Skill-Paket `skill-package/`. Repo ist **öffentlich** (für den HA-Marketplace).

## Sprache & Stil
- Antworten, Kommentare und Commit-Messages auf Deutsch.
- Knapp antworten, ich lese oft am Handy.

## Arbeitsweise
- Bei unklaren oder größeren Aufgaben erst nachfragen statt raten.
  Für neue Ideen nutze ich /grill-me.
- Kleine, nachvollziehbare Änderungen statt großer Umbauten.
- Nichts löschen oder überschreiben, ohne vorher zu fragen.
- Keine Secrets (Tokens, Passwörter, Zugangsdaten) committen.
  Die gehören in nicht versionierte Dateien, die in .gitignore stehen.

## Git
- Nicht direkt auf main arbeiten: Branch + Pull Request.
- Commit-Messages: kurz, im Imperativ, was und warum.

## Zentrales Wissen
- Meine Infrastruktur (Pi, Home Assistant, Cloudflare, Domain, MCP), Abläufe,
  Skills und Vorlieben stehen im privaten Repo `Greg0630/claude-wissen`.
- Zu Beginn jeder Aufgabe dazuholen (Cloud: `add_repo`, lokal: Klon) und
  `arbeitsweise.md` lesen; den Rest nach der Tabelle im README.
- Inhalte daraus nie in dieses Repo kopieren. Neues projektübergreifendes
  Wissen dort per Branch + PR nachtragen.

## Projekt-Gedächtnis
- `PROJEKT-UEBERSICHT.md` aktuell halten: Funktionen, Technik, Abläufe,
  abgelehnte und zurückgestellte Ideen.

## Öffentliches Repo
- Dieses Repo ist öffentlich. Vor jedem Commit prüfen: keine Secrets, keine privaten
  Adressen (Domain, IPs), keine Familiendaten. In Doku Platzhalter wie `DEINE-ADRESSE`.

## Befehle
- Tests: `python -m pytest -q -o asyncio_mode=auto tests`
  (braucht `pytest-homeassistant-custom-component`).
- Veröffentlichen: Bei jeder Code-Änderung die Version in `manifest.json` erhöhen.
  Nach dem Merge legt `.github/workflows/release.yml` das Release `vX.Y.Z` an;
  HA zeigt es im Marketplace als Update. Danach HA neu starten (nur nach Rückfrage).
- Skill-Sprachmodell ändern: `skill-package/interactionModels/custom/de-DE.json`
  per SMAPI hochladen und im Simulator prüfen.
