# Projekt-Übersicht

Gedächtnis zwischen Sitzungen. Nur aktueller Stand – Abgelöstes löschen.
Stand: 2026-12-19

## Worum geht es
„Alexa, starte den KI-Modus“ → Alexa sagt „O.k.“, danach gehen Fragen und Nachfragen
ohne „Alexa“ an einen KI-Agenten in Home Assistant. Antworten kurz und vorlesbar.

## Funktionen
- Start mit „starte den KI-Modus“ oder direkt „frag KI-Modus, …“ (Antwort sofort, Sitzung bleibt offen).
- Nachfragen im selben Gespräch; Ende bei Stille, „Stopp“, „Danke“, „Tschüss“.
- Länge: ca. 250 Zeichen, mit „ausführlich/genauer“ ca. 500; hart gekürzt bei 350/650.
- „Weiter“/„mehr“: liest den gekürzten Rest; ohne Rest erzählt die KI weiter.
- „Schick mir das“: Originalfrage + ganze Antwort (inkl. aller „weiter“-Teile, max. 2500 Zeichen)
  als Benachrichtigung der HA-App ans in den Optionen gewählte Handy.
- Gedächtnis nur innerhalb einer Sitzung.
- Fehleransage: „Das hat nicht geklappt, frag bitte nochmal.“ (Sitzung bleibt offen).
- Eigenes Icon (`brand/`).

## Technik
- HA-Integration `alexa_ki` (Version in `manifest.json`), Endpunkt `https://DEINE-ADRESSE/api/alexa_ki`,
  ohne HA-Login; Echtheit über Amazons Signatur (`verify.py`).
- Zeitbudget 7 s für Zertifikatsabruf + KI (Alexa wartet ca. 8 s).
- Skill im Entwicklungsmodus, nur eigenes Amazon-Konto. Zertifikatstyp im Skill-Endpunkt: „Wildcard“
  (Cloudflare-Zertifikat); mit „Trusted“ ruft Alexa nie an.
- Sprachmodell: FrageIntent `{frage}` mit Slot-Typ FREITEXT; kurze Befehle („weiter“, „schick mir das“)
  stehen als Beispielwerte drin, sonst landen sie im Fallback.
- KI-Agent (nicht im Repo, in HA): eigener Gemini-Subentry „Alexa KI“, Flash-Lite-Modell, Google-Suche an,
  keine KI-Tools/Gerätesteuerung. Anweisung als Template mit Datum, Wohnort und lesendem
  Gerätestatus (Waschmaschine, Geschirrspüler, 2 Backöfen über Home Connect).

## Bauen, Testen, Veröffentlichen
- Tests: siehe `CLAUDE.md` → Befehle. Integrationstests laufen mit HA 2026.2.3 aus
  `pytest-homeassistant-custom-component`; neuere HA-Quellen bei Bedarf auf GitHub prüfen.
- Ende-zu-Ende: Alexa-Simulator über SMAPI (`/v2/skills/{id}/stages/development/simulations`).
- Release: Version in `manifest.json` erhöhen → PR mergen → Workflow `release.yml` legt
  Release `vX.Y.Z` an → HA zeigt Update im Marketplace → installieren → HA-Neustart (nur nach Rückfrage).
  Direkt nach dem Neustart ist der Agent kurz noch nicht geladen („Agent … not found“).

## Arbeitsweise in diesem Projekt
- Repo öffentlich: keine Adressen, Skill-IDs von Produktivsystemen nur als Platzhalter.
- Alexa sagt „O.k.“, nicht „Ja“ (ausdrücklicher Wunsch).

## Abgelehnt – nicht wieder vorschlagen
- Alexa-hosted Skill / AWS Lambda als Weg (2026-12-18, Alexa-hosted nicht mehr anlegbar, AWS unnötig).
- Assist-Zugriff (Gerätesteuerung) für den Agenten (2026-12-19, nur lesend gewünscht).
- Einkaufsliste und Termine über die KI (2026-12-19, kann Alexa selbst).

## Zurückgestellt
- Ungekürzte Antwort als Karte in der Alexa-App (2026-12-19, angeboten, nicht gewählt).
- Antwort als Text auf Echo Show (2026-12-19, nur sinnvoll mit Display).
- Mail verfassen und versenden (2026-12-19, abgeraten; Entwurf geht per „schick mir das“ aufs Handy).

## Offene Punkte
- Am Echo noch nicht getestet: „weiter“, „schick mir das“, Gerätestatus mit laufendem Gerät (2026-12-19).
- Harmlose Kryptografie-Warnung (negatives Seriennummer-Zertifikat im certifi-Bundle) im HA-Log (2026-12-18).
