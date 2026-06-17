from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


def _dev_mock_fernet_key() -> str:
    import base64
    import hashlib

    return base64.urlsafe_b64encode(hashlib.sha256(b"sf-copilot-dev-mock").digest()).decode()


def _get_fernet() -> Fernet:
    settings = get_settings()
    key = settings.encryption_key
    if not key and settings.dev_mock_mode:
        key = _dev_mock_fernet_key()
    if not key:
        raise RuntimeError("ENCRYPTION_KEY is not configured")
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt_value(plaintext: str) -> str:
    return _get_fernet().encrypt(plaintext.encode()).decode()


def decrypt_value(ciphertext: str) -> str:
    try:
        return _get_fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken as exc:
        raise RuntimeError("Failed to decrypt stored value") from exc
