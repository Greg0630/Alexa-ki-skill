# Alexa KI

„Alexa, starte den KI-Modus“: Alexa antwortet „O.k.“, danach gehen Fragen und Nachfragen an einen KI-Agenten in Home Assistant. Die Antworten sind kurz und werden vorgelesen.

## So funktioniert es

```
Echo → Amazon → https://<deine-adresse>/api/alexa_ki → Integration „Alexa KI“ → KI-Agent in HA
```

- Die Integration läuft in Home Assistant. Du brauchst weder AWS noch einen Token.
- Jede Anfrage wird geprüft: Amazons Signatur, Zertifikat, Zeitstempel und Skill-ID. Alles andere wird abgelehnt.
- Nachfragen: Die Gesprächs-ID wird in der Alexa-Sitzung mitgegeben. Jeder neue Start beginnt ein neues Gespräch.
- Länge: Der Agent zielt auf ca. 250 Zeichen, mit „ausführlich“ auf ca. 500 Zeichen. Die Integration kürzt zur Sicherheit hart bei 350 bzw. 650 Zeichen, möglichst am Satzende.
- Ende: bei Stille, „Stopp“, „Danke“ oder „Tschüss“.
- Direkt fragen: „Alexa, frag KI-Modus, wie hoch ist die Zugspitze.“ Danach sind Nachfragen wie gewohnt möglich.
- „Weiter“: liest den gekürzten Rest der letzten Antwort vor. Gibt es keinen Rest, erzählt die KI weiter.
- „Schick mir das“: schickt die letzte Frage mit der ganzen Antwort, inklusive aller Teile nach „weiter“, als Benachrichtigung an ein Handy mit der HA-App. Das Handy wählst du in den Optionen der Integration.

## Einrichtung (geht am Handy)

1. **Integration installieren:** Marketplace (HACS) → Benutzerdefinierte Repositories → `greg0630/alexa-ki-skill`, Typ Integration → herunterladen → Home Assistant neu starten.
2. **Skill anlegen:** Die Dateien in `skill-package/` (Sprachmodell `de-DE`, Aufrufname „k. i. modus“) werden mit `ask-cli` eingespielt. Als Endpunkt wird `https://<deine-adresse>/api/alexa_ki` eingetragen, Zertifikatstyp **„Wildcard“**. Cloudflare liefert ein Wildcard-Zertifikat (`*.domain`) aus; mit „Trusted“ meldet Alexa nur „Skill nicht erreichbar“, und die Anfrage kommt nie an.
3. **Integration einrichten:** Einstellungen → Geräte & Dienste → Integration hinzufügen → „Alexa KI“. Dort die Skill-ID (`amzn1.ask.skill.…`) eintragen und den KI-Agenten wählen.
4. **Testen:** „Alexa, starte den KI-Modus“.

## Entwicklung

```
pip install pytest-homeassistant-custom-component
pytest -o asyncio_mode=auto tests
```
