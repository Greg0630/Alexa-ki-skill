"""Konstanten für Alexa KI."""

DOMAIN = "alexa_ki"
API_PATH = "/api/alexa_ki"

CONF_SKILL_ID = "skill_id"
CONF_AGENT_ID = "agent_id"
CONF_NOTIFY = "notify_service"

LANGUAGE = "de"

# Alexa wartet ca. 8 Sekunden auf die Antwort. Gemeinsames Zeitbudget für
# Zertifikatsabruf und KI, mit Luft für das Netz zu Amazon zurück.
REQUEST_BUDGET = 7.0
CERT_FETCH_TIMEOUT = 2.0
MIN_AGENT_TIME = 1.0
NOTIFY_TIMEOUT = 3.0

# Harte Obergrenzen (Zeichen). Die Anweisung des Agenten zielt auf 250 bzw. 500.
MAX_CHARS_SHORT = 350
MAX_CHARS_DETAIL = 650
# Obergrenze für die gespeicherte Antwort („weiter“, „schick mir das“).
# Hält Sitzung und Push-Nachricht (FCM: ca. 4 KB) klein. Bei max. 600 Token
# des Agenten wird sie praktisch nie erreicht.
MAX_CHARS_STORED = 2000

SLOT_QUESTION = "frage"
INTENT_QUESTION = "FrageIntent"

TEXT_LAUNCH = "O.k."
TEXT_BYE = "Tschüss."
TEXT_HELP = (
    "Stell einfach deine Frage. Mit weiter hörst du mehr, mit schick mir das kommt "
    "die Antwort aufs Handy. Mit Stopp beendest du den KI-Modus."
)
TEXT_NOT_UNDERSTOOD = "Das habe ich nicht verstanden, frag bitte nochmal."
TEXT_ERROR = "Das hat nicht geklappt, frag bitte nochmal."
TEXT_SENT = "Ist auf deinem Handy."
TEXT_SEND_FAILED = "Das Schicken hat nicht geklappt."
TEXT_NOTHING_TO_SEND = "Es gibt noch keine Antwort zum Schicken."
TEXT_NO_PHONE = "Dafür ist noch kein Handy eingestellt."
NOTIFY_TITLE = "KI-Modus"
CONTINUE_QUESTION = "Erzähl weiter."
