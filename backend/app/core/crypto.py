"""AES-256-GCM encryption for files and the most sensitive columns."""

import hashlib
import os
from functools import lru_cache

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import Dialect, LargeBinary
from sqlalchemy.types import TypeDecorator

from app.core.config import get_settings

NONCE_BYTES = 12


@lru_cache
def _cipher() -> AESGCM:
    secret = get_settings().field_encryption_secret.get_secret_value()
    # The secret is already random, so a plain hash is enough to get a 256-bit key.
    return AESGCM(hashlib.sha256(secret.encode()).digest())


def encrypt(data: bytes, context: str) -> bytes:
    """`context` must match on decryption, so ciphertext cannot be swapped between places."""
    nonce = os.urandom(NONCE_BYTES)
    return nonce + _cipher().encrypt(nonce, data, context.encode())


def decrypt(data: bytes, context: str) -> bytes:
    return _cipher().decrypt(data[:NONCE_BYTES], data[NONCE_BYTES:], context.encode())


class EncryptedText(TypeDecorator[str]):
    """A text column stored encrypted. It cannot be searched or sorted in SQL."""

    impl = LargeBinary
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Dialect) -> bytes | None:
        return None if value is None else encrypt(value.encode(), "field")

    def process_result_value(self, value: bytes | None, dialect: Dialect) -> str | None:
        return None if value is None else decrypt(value, "field").decode()
