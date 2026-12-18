"""Tests für die Echtheitsprüfung der Alexa-Anfragen."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
import pytest

from custom_components.alexa_ki import verify

NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)
SKILL = "amzn1.ask.skill.test"


def _name(cn: str) -> x509.Name:
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn)])


def _make_chain(san: str = "echo-api.amazon.com"):
    root_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    leaf_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    root = (
        x509.CertificateBuilder()
        .subject_name(_name("Test Root"))
        .issuer_name(_name("Test Root"))
        .public_key(root_key.public_key())
        .serial_number(1)
        .not_valid_before(NOW - timedelta(days=10))
        .not_valid_after(NOW + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True
        )
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(root_key.public_key()), critical=False)
        .sign(root_key, hashes.SHA256())
    )
    leaf = (
        x509.CertificateBuilder()
        .subject_name(_name(san))
        .issuer_name(root.subject)
        .public_key(leaf_key.public_key())
        .serial_number(2)
        .not_valid_before(NOW - timedelta(days=1))
        .not_valid_after(NOW + timedelta(days=30))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(san)]), critical=False)
        .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(root_key.public_key()), critical=False
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(root_key, hashes.SHA256())
    )
    pem = leaf.public_bytes(serialization.Encoding.PEM)
    return root, pem, leaf_key


def _sign(key, body: bytes) -> str:
    return base64.b64encode(key.sign(body, padding.PKCS1v15(), hashes.SHA256())).decode()


@pytest.mark.parametrize(
    "url",
    [
        "https://s3.amazonaws.com/echo.api/echo-api-cert.pem",
        "https://s3.amazonaws.com:443/echo.api/echo-api-cert.pem",
        "https://s3.amazonaws.com/echo.api/../echo.api/echo-api-cert.pem",
        "HTTPS://s3.AmazonAWS.com/echo.api/echo-api-cert.pem",
    ],
)
def test_cert_url_ok(url):
    verify.check_cert_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://s3.amazonaws.com/echo.api/echo-api-cert.pem",
        "https://notamazon.com/echo.api/echo-api-cert.pem",
        "https://s3.amazonaws.com/EcHo.aPi/echo-api-cert.pem",
        "https://s3.amazonaws.com/invalid.path/echo-api-cert.pem",
        "https://s3.amazonaws.com:563/echo.api/echo-api-cert.pem",
        "https://s3.amazonaws.com/echo.api/../evil/cert.pem",
        "https://s3.amazonaws.com/echo.api/%2E%2E/fremder-bucket/x.pem",
        "https://s3.amazonaws.com/echo.api/%2e%2e/%2e%2e/x.pem",
    ],
)
def test_cert_url_rejected(url):
    with pytest.raises(verify.VerificationError):
        verify.check_cert_url(url)


def test_signature_ok():
    root, pem, key = _make_chain()
    body = b'{"hello": "alexa"}'
    pub = verify.load_signing_key(pem, [root], NOW)
    verify.check_signature(pub, _sign(key, body), body)


def test_signature_tampered_body():
    root, pem, key = _make_chain()
    pub = verify.load_signing_key(pem, [root], NOW)
    with pytest.raises(verify.VerificationError):
        verify.check_signature(pub, _sign(key, b"original"), b"geaendert")


def test_wrong_san_rejected():
    root, pem, _ = _make_chain(san="evil.example.com")
    with pytest.raises(verify.VerificationError):
        verify.load_signing_key(pem, [root], NOW)


def test_untrusted_root_rejected():
    _, pem, _ = _make_chain()
    other_root, _, _ = _make_chain()
    with pytest.raises(verify.VerificationError):
        verify.load_signing_key(pem, [other_root], NOW)


def test_expired_rejected():
    root, pem, _ = _make_chain()
    with pytest.raises(verify.VerificationError):
        verify.load_signing_key(pem, [root], NOW + timedelta(days=60))


def test_real_amazon_chain():
    """Echte (abgelaufene) Amazon-Kette, geprüft zu einem Zeitpunkt, als sie gültig war."""
    path = Path(__file__).parent / "fixtures" / "echo-api-cert-12.pem"
    import certifi

    roots = verify.load_roots(Path(certifi.where()).read_bytes())
    assert len(roots) > 100
    when = datetime(2023, 6, 1, tzinfo=timezone.utc)
    verify.load_signing_key(path.read_bytes(), roots, when)


def _payload(ts: datetime, app: str = SKILL) -> dict:
    return {
        "context": {"System": {"application": {"applicationId": app}}},
        "request": {"timestamp": ts.strftime("%Y-%m-%dT%H:%M:%SZ")},
    }


def test_request_ok():
    verify.check_request(_payload(NOW - timedelta(seconds=10)), SKILL, NOW)


def test_request_too_old():
    with pytest.raises(verify.VerificationError):
        verify.check_request(_payload(NOW - timedelta(seconds=200)), SKILL, NOW)


def test_request_wrong_skill():
    with pytest.raises(verify.VerificationError):
        verify.check_request(_payload(NOW, app="amzn1.ask.skill.fremd"), SKILL, NOW)


@pytest.mark.parametrize(
    "payload",
    [
        [],
        "text",
        {"request": "x"},
        {"request": {"timestamp": 12345}},
        {"request": {"timestamp": "kein datum"}},
        {"request": {"timestamp": NOW.strftime("%Y-%m-%dT%H:%M:%SZ")}, "context": {"System": None}},
        {"request": {"timestamp": NOW.strftime("%Y-%m-%dT%H:%M:%SZ")}, "context": [], "session": "x"},
    ],
)
def test_request_malformed_is_clean_rejection(payload):
    with pytest.raises(verify.VerificationError):
        verify.check_request(payload, SKILL, NOW)
