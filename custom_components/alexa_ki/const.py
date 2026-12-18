"""Konstanten für Alexa KI."""

DOMAIN = "alexa_ki"
API_PATH = "/api/alexa_ki"

CONF_SKILL_ID = "skill_id"
CONF_AGENT_ID = "agent_id"

LANGUAGE = "de"

# Alexa wartet ca. 8 Sekunden auf die Antwort. Etwas Luft für Netz und Prüfung.
AGENT_TIMEOUT = 6.5

# Harte Obergrenzen (Zeichen). Die Anweisung des Agenten zielt auf 250 bzw. 500.
MAX_CHARS_SHORT = 350
MAX_CHARS_DETAIL = 650

SLOT_QUESTION = "frage"
INTENT_QUESTION = "FrageIntent"

TEXT_LAUNCH = "O.k."
TEXT_BYE = "Tschüss."
TEXT_HELP = "Stell einfach deine Frage. Mit Stopp beendest du den KI-Modus."
TEXT_NOT_UNDERSTOOD = "Das habe ich nicht verstanden, frag bitte nochmal."
TEXT_ERROR = "Das hat nicht geklappt, frag bitte nochmal."
