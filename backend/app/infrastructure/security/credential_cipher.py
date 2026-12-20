"""Authenticated encryption for supplier credentials and authenticator secrets at rest."""

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config.settings import Settings


class CredentialCipher:
    """Encrypts credentials; decryption failures are explicit, never ignored.

    Encrypts with CREDENTIAL_ENCRYPTION_KEY; also reads what the keys listed in
    CREDENTIAL_ENCRYPTION_KEYS_OLD encrypted, until `flask rotate-credentials` rewrites it."""

    def __init__(self, settings: Settings) -> None:
        keys = [settings.credential_encryption_key.get_secret_value()]
        keys += Settings.parse_csv(settings.credential_encryption_keys_old.get_secret_value())
        self._fernet = MultiFernet([Fernet(key) for key in keys])

    def encrypt(self, plaintext: str) -> bytes:
        if not plaintext:
            raise ValueError("Credential plaintext must not be empty")
        return self._fernet.encrypt(plaintext.encode("utf-8"))

    def decrypt(self, ciphertext: bytes) -> str:
        try:
            return self._fernet.decrypt(ciphertext).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError) as exc:
            raise ValueError("Stored credential could not be decrypted") from exc

    def encrypt_bytes(self, content: bytes) -> bytes:
        return self._fernet.encrypt(content)

    def decrypt_bytes(self, content: bytes) -> bytes:
        try:
            return self._fernet.decrypt(content)
        except InvalidToken as exc:
            raise ValueError("Encrypted with another key, or damaged") from exc

    def rotate(self, ciphertext: bytes) -> bytes:
        """The same value, encrypted again with the current key."""

        try:
            return self._fernet.rotate(ciphertext)
        except InvalidToken as exc:
            raise ValueError("Stored credential could not be decrypted") from exc
