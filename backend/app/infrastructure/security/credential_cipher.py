"""Authenticated encryption for supplier credentials at rest."""

from cryptography.fernet import Fernet, InvalidToken

from app.core.config.settings import Settings


class CredentialCipher:
    """Encrypts credentials; decryption failures are explicit, never ignored."""

    def __init__(self, settings: Settings) -> None:
        self._fernet = Fernet(settings.credential_encryption_key.get_secret_value())

    def encrypt(self, plaintext: str) -> bytes:
        if not plaintext:
            raise ValueError("Credential plaintext must not be empty")
        return self._fernet.encrypt(plaintext.encode("utf-8"))

    def decrypt(self, ciphertext: bytes) -> str:
        try:
            return self._fernet.decrypt(ciphertext).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError) as exc:
            raise ValueError("Stored credential could not be decrypted") from exc
