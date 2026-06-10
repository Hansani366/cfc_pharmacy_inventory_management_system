"""Prescription-image encryption at rest (Phase 2 compliance gate).

Fernet (AES-128-CBC + HMAC) via the `cryptography` package, which is already
a transitive dependency of python-jose. The key comes from
`PRESCRIPTION_ENC_KEY` in .env; when unset we generate an ephemeral key so
the demo still works, but images become unreadable after a restart — a loud
warning makes sure nobody ships that to production.
"""

import logging

from cryptography.fernet import Fernet

from .config import settings

log = logging.getLogger("uvicorn.error")

_fernet: Fernet | None = None


def get_fernet() -> Fernet:
    global _fernet
    if _fernet is None:
        key = (settings.prescription_enc_key or "").strip()
        if not key:
            key = Fernet.generate_key().decode()
            log.warning(
                "PRESCRIPTION_ENC_KEY is not set — generated an EPHEMERAL key. "
                "Stored prescription images will be unreadable after a restart. "
                "Set a persistent key in .env for production."
            )
        _fernet = Fernet(key.encode() if isinstance(key, str) else key)
    return _fernet


def encrypt_bytes(data: bytes) -> bytes:
    return get_fernet().encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    return get_fernet().decrypt(token)
