"""Unit tests for password hashing, JWT tokens, AES-256-GCM vault, and SSRF protection."""

from __future__ import annotations

import jwt
import pytest

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    decrypt_secret,
    encrypt_secret,
    hash_password,
    mask_secret,
    verify_password,
)
from app.core.ssrf import UnsafeURLError, validate_public_http_url


def test_password_hash_and_verify() -> None:
    hashed = hash_password("StrongPass!2026")
    assert hashed != "StrongPass!2026"
    assert verify_password("StrongPass!2026", hashed) is True
    assert verify_password("wrong-pass", hashed) is False


def test_aes_256_gcm_vault_roundtrip() -> None:
    secret = "sk-test-1234567890abcdef"
    encrypted = encrypt_secret(secret)
    assert encrypted.startswith("v1:")
    assert secret not in encrypted
    assert decrypt_secret(encrypted) == secret
    assert mask_secret(secret) == "sk-t...cdef"


def test_jwt_access_and_refresh_types() -> None:
    access = create_access_token("u1", "a@example.com", "admin")
    refresh = create_refresh_token("u1")
    decoded_access = decode_token(access, expected_type="access")
    assert decoded_access["sub"] == "u1"
    with pytest.raises(jwt.InvalidTokenError):
        decode_token(refresh, expected_type="access")


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://localhost:8000",
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/internal",
        "http://192.168.1.50",
        "file:///etc/passwd",
        "ftp://example.com",
        "http://service.internal/api",
    ],
)
def test_ssrf_blocks_unsafe_urls(bad_url: str) -> None:
    with pytest.raises(UnsafeURLError):
        validate_public_http_url(bad_url, resolve_dns=False)


def test_ssrf_allows_public_https_url_syntax() -> None:
    normalized = validate_public_http_url("example.com/pricing", resolve_dns=False)
    assert normalized == "https://example.com/pricing"


def test_postgres_url_normalization_for_psycopg3() -> None:
    s1 = Settings(database_url="postgres://user:pass@db.example.com:5432/leadpulse")
    s2 = Settings(database_url="postgresql://user:pass@db.example.com:5432/leadpulse")
    assert s1.database_url.startswith("postgresql+psycopg://")
    assert s2.database_url.startswith("postgresql+psycopg://")
