"""Prüft, ob eine Anfrage wirklich von Amazon Alexa kommt.

Umsetzung der Amazon-Vorgaben für eigene HTTPS-Endpunkte:
https://developer.amazon.com/en-US/docs/alexa/custom-skills/host-a-custom-skill-as-a-web-service.html
Ohne Home-Assistant-Abhängigkeit, damit es sich einzeln testen lässt.
"""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
import posixpath
from typing import Any
from urllib.parse import unquote, urlsplit

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509 import DNSName
from cryptography.x509.verification import PolicyBuilder, Store

CERT_HOST = "s3.amazonaws.com"
CERT_PATH_PREFIX = "/echo.api/"
CERT_SAN = "echo-api.amazon.com"
MAX_TIMESTAMP_AGE = timedelta(seconds=150)


class VerificationError(Exception):
    """Anfrage ist nicht nachweislich von Alexa."""


def check_cert_url(url: str) -> None:
    """Die Adresse der Zertifikatskette muss auf Amazons Ablage zeigen."""
    parts = urlsplit(url)
    if parts.scheme.lower() != "https":
        raise VerificationError("Zertifikat-URL ist nicht https")
    if (parts.hostname or "").lower() != CERT_HOST:
        raise VerificationError("Zertifikat-URL hat falschen Host")
    if parts.port not in (None, 443):
        raise VerificationError("Zertifikat-URL hat falschen Port")
    # Erst dekodieren, dann normalisieren: sonst schlüpft %2E%2E (= ..) durch.
    path = posixpath.normpath(unquote(parts.path))
    if not path.startswith(CERT_PATH_PREFIX):
        raise VerificationError("Zertifikat-URL hat falschen Pfad")


def load_roots(pem_bundle: bytes) -> list[x509.Certificate]:
    """Wurzelzertifikate einzeln laden, unlesbare überspringen."""
    marker = b"-----END CERTIFICATE-----"
    roots = []
    for block in pem_bundle.split(marker):
        if b"-----BEGIN CERTIFICATE-----" not in block:
            continue
        try:
            roots.append(x509.load_pem_x509_certificate(block + marker))
        except ValueError:
            continue
    return roots


def load_signing_key(pem_chain: bytes, roots: list[x509.Certificate], now: datetime) -> rsa.RSAPublicKey:
    """Kette prüfen (gültig, echo-api.amazon.com, vertrauenswürdige Wurzel) und Schlüssel liefern."""
    try:
        certs = x509.load_pem_x509_certificates(pem_chain)
    except ValueError as err:
        raise VerificationError("Zertifikatskette nicht lesbar") from err
    verifier = (
        PolicyBuilder()
        .store(Store(roots))
        .time(now)
        .build_server_verifier(DNSName(CERT_SAN))
    )
    try:
        verifier.verify(certs[0], certs[1:])
    except Exception as err:  # noqa: BLE001 - jede Abweichung heißt: ablehnen
        raise VerificationError(f"Zertifikatskette ungültig: {err}") from err
    key = certs[0].public_key()
    if not isinstance(key, rsa.RSAPublicKey):
        raise VerificationError("Unerwarteter Schlüsseltyp")
    return key


def check_signature(key: rsa.RSAPublicKey, signature_b64: str, body: bytes) -> None:
    """Signature-256 (SHA-256 mit RSA) über den unveränderten Anfragetext prüfen."""
    try:
        signature = base64.b64decode(signature_b64, validate=True)
        key.verify(signature, body, padding.PKCS1v15(), hashes.SHA256())
    except (InvalidSignature, ValueError) as err:
        raise VerificationError("Signatur ungültig") from err


def get_path(data: Any, *keys: str) -> Any:
    """Verschachtelt lesen; liefert None, sobald eine Ebene kein Objekt ist."""
    for key in keys:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def check_request(payload: Any, skill_id: str, now: datetime) -> None:
    """Zeitstempel (max. 150 s) und Skill-ID prüfen. Verträgt beliebig kaputte Eingaben."""
    if not isinstance(payload, dict):
        raise VerificationError("Anfrage ist kein Objekt")
    raw = get_path(payload, "request", "timestamp")
    if not isinstance(raw, str):
        raise VerificationError("Zeitstempel fehlt")
    try:
        stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as err:
        raise VerificationError("Zeitstempel ungültig") from err
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    if abs(now - stamp) > MAX_TIMESTAMP_AGE:
        raise VerificationError("Zeitstempel zu alt")

    app_id = get_path(payload, "context", "System", "application", "applicationId") or get_path(
        payload, "session", "application", "applicationId"
    )
    if app_id != skill_id:
        raise VerificationError("Falsche Skill-ID")
