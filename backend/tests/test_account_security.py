"""Lockout, password reset, e-mail check, authenticator codes, key rotation, token purge."""

import base64
import re
import types
from datetime import timedelta

import pytest
from cryptography.fernet import Fernet
from pydantic import SecretStr, ValidationError

from app.application.services import auth_service as auth_module
from app.cli import reset_mfa, rotate_credentials
from app.core.config.settings import Settings
from app.domain.services import totp
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.identity import AccountToken, RevokedToken, User
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierCredential
from app.infrastructure.persistence.models.system import Notification
from app.infrastructure.security.credential_cipher import CredentialCipher
from app.infrastructure.vision.barcode import read_codes
from tests.conftest import PASSWORD

pytestmark = pytest.mark.security
NEW_PASSWORD = "a-brand-new-passphrase"


@pytest.fixture
def mailbox(app) -> list[tuple[str, str, str]]:
    sent: list[tuple[str, str, str]] = []
    app.extensions["container"].notification_service._send = lambda *mail: sent.append(mail)
    return sent


@pytest.fixture
def clock(monkeypatch) -> list[float]:
    now = [1_800_000_000.0]
    monkeypatch.setattr(auth_module, "time", types.SimpleNamespace(time=lambda: now[0]))
    return now


def register(client, email="jane@example.com"):
    body = {"email": email, "password": PASSWORD, "first_name": "Jane", "last_name": "Doe"}
    response = client.post("/api/v1/auth/register", json=body)
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json['access_token']}"}


def login(client, email="jane@example.com", password=PASSWORD, **extra):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password, **extra})


def link_token(mail: tuple[str, str, str]) -> str:
    found = re.search(r"jeton=([\w-]+)", mail[2])
    assert found, mail[2]
    return found.group(1)


def test_totp_matches_rfc_6238_and_a_code_works_once():
    secret = base64.b32encode(b"12345678901234567890").decode()
    assert totp.code_at(secret, 59 // 30) == "287082"  # RFC 6238 vector, 6 digits
    assert totp.matching_step(secret, "287082", 59) == 1
    assert totp.matching_step(secret, "287 082", 75) == 1  # one step of drift, spaces typed
    assert totp.matching_step(secret, "287082", 59, after=1) is None
    assert totp.matching_step(secret, "28708", 59) is None


def test_ten_wrong_passwords_lock_the_account_and_a_reset_unlocks_it(client, mailbox):
    register(client)
    for _ in range(10):
        assert login(client, password="wrong-password-x").json["code"] == "invalid_credentials"
    locked = login(client)
    assert (locked.status_code, locked.json["code"]) == (429, "account_locked")

    client.post("/api/v1/auth/password/forgot", json={"email": "jane@example.com"})
    reset = {"token": link_token(mailbox[-1]), "new_password": NEW_PASSWORD}
    assert client.post("/api/v1/auth/password/reset", json=reset).status_code == 204
    assert login(client, password=NEW_PASSWORD).status_code == 200


def test_a_right_password_resets_the_count(client):
    register(client)
    for _ in range(9):
        login(client, password="wrong-password-x")
    assert login(client).status_code == 200
    assert login(client, password="wrong-password-x").json["code"] == "invalid_credentials"
    assert login(client).status_code == 200


def test_password_reset_link(app, client, mailbox):
    headers = register(client)
    mailbox.clear()
    unknown = client.post("/api/v1/auth/password/forgot", json={"email": "nobody@example.com"})
    assert unknown.status_code == 202 and mailbox == []

    assert (
        client.post("/api/v1/auth/password/forgot", json={"email": "jane@example.com"}).status_code
        == 202
    )
    assert "/mot-de-passe/nouveau?jeton=" in mailbox[0][2]
    token = link_token(mailbox[0])
    with app.extensions["container"].database.session() as session:
        stored = session.query(AccountToken).filter_by(purpose="reset").one()
        assert stored.token_hash != token  # only the digest is kept
        assert all(n.payload == {} for n in session.query(Notification))  # link left the db

    reset = {"token": token, "new_password": NEW_PASSWORD}
    assert client.post("/api/v1/auth/password/reset", json=reset).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401  # sessions ended
    again = client.post("/api/v1/auth/password/reset", json=reset)
    assert (again.status_code, again.json["code"]) == (400, "invalid_token")
    assert login(client).status_code == 401
    assert login(client, password=NEW_PASSWORD).status_code == 200


def test_a_password_change_cancels_a_pending_reset_link(client, mailbox):
    headers = register(client)
    client.post("/api/v1/auth/password/forgot", json={"email": "jane@example.com"})
    token = link_token(mailbox[-1])
    change = {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    assert client.post("/api/v1/account/password", json=change, headers=headers).status_code == 204
    reset = {"token": token, "new_password": "an-attacker-passphrase"}
    assert client.post("/api/v1/auth/password/reset", json=reset).json["code"] == "invalid_token"
    assert login(client, password=NEW_PASSWORD).status_code == 200


def test_a_new_link_replaces_the_previous_one_and_links_expire(app, client, mailbox):
    register(client)
    for _ in range(2):
        client.post("/api/v1/auth/password/forgot", json={"email": "jane@example.com"})
    first, second = link_token(mailbox[-2]), link_token(mailbox[-1])
    reset = {"token": first, "new_password": NEW_PASSWORD}
    assert client.post("/api/v1/auth/password/reset", json=reset).json["code"] == "invalid_token"

    with app.extensions["container"].database.session() as session:
        for row in session.query(AccountToken):
            row.expires_at = utcnow() - timedelta(seconds=1)
    reset["token"] = second
    assert client.post("/api/v1/auth/password/reset", json=reset).json["code"] == "invalid_token"


def test_without_smtp_the_link_waits_and_an_old_one_is_not_sent(app, client):
    register(client)
    client.post("/api/v1/auth/password/forgot", json={"email": "jane@example.com"})
    with app.extensions["container"].database.session() as session:
        mails = session.query(Notification).filter(Notification.sent_at.is_(None)).all()
        assert {m.kind for m in mails} == {"account.verify", "account.reset"}
        for mail in mails:
            mail.created_at = utcnow() - timedelta(days=3)
    sent: list[tuple[str, str, str]] = []
    service = app.extensions["container"].notification_service
    service._send = lambda *mail: sent.append(mail)
    assert service.send_pending() == 0 and sent == []  # expired links are dropped, not sent


def test_email_verification(client, mailbox):
    headers = register(client)
    assert "/compte/confirmer?jeton=" in mailbox[0][2]
    assert client.get("/api/v1/auth/me", headers=headers).json["email_verified"] is False
    body = {"token": link_token(mailbox[0])}
    assert client.post("/api/v1/auth/email/verify", json=body).status_code == 204
    assert client.get("/api/v1/auth/me", headers=headers).json["email_verified"] is True
    assert client.post("/api/v1/auth/email/resend", headers=headers).status_code == 202
    assert len(mailbox) == 1  # already confirmed: nothing more is sent


def turn_on_mfa(client, headers, clock) -> str:
    secret = client.post("/api/v1/auth/mfa/setup", headers=headers).json["secret"]
    code = totp.code_at(secret, int(clock[0]) // 30)
    assert (
        client.post("/api/v1/auth/mfa/enable", json={"code": code}, headers=headers).status_code
        == 204
    )
    return secret


def test_authenticator_codes_at_sign_in(client, clock):
    headers = register(client)
    setup = client.post("/api/v1/auth/mfa/setup", headers=headers).json
    assert setup["uri"].startswith("otpauth://totp/Rickie%20Collection%3Ajane%40example.com?")
    picture = base64.b64decode(setup["qr"].removeprefix("data:image/png;base64,"))
    assert read_codes(picture) == [setup["uri"][:100]]
    wrong = client.post("/api/v1/auth/mfa/enable", json={"code": "000000"}, headers=headers)
    assert wrong.json["code"] == "invalid_code"
    secret = turn_on_mfa(client, headers, clock)
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401  # sessions ended

    assert login(client).json["code"] == "mfa_code_required"
    used = totp.code_at(secret, int(clock[0]) // 30)
    assert login(client, code=used).json["code"] == "invalid_code"  # the enabling code, again
    clock[0] += 30
    signed_in = login(client, code=totp.code_at(secret, int(clock[0]) // 30))
    assert signed_in.status_code == 200
    headers = {"Authorization": f"Bearer {signed_in.json['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=headers).json["mfa_enabled"] is True

    clock[0] += 30
    off = {"password": PASSWORD, "code": totp.code_at(secret, int(clock[0]) // 30)}
    assert client.post("/api/v1/auth/mfa/disable", json=off, headers=headers).status_code == 204
    assert login(client).status_code == 200


def test_wrong_codes_count_towards_the_lock(client, clock):
    headers = register(client)
    turn_on_mfa(client, headers, clock)
    for _ in range(10):
        login(client, code="000000")
    assert login(client).json["code"] == "account_locked"


def test_a_lost_phone_is_reset_from_the_command_line(app, client, clock):
    headers = register(client)
    turn_on_mfa(client, headers, clock)
    assert login(client).json["code"] == "mfa_code_required"
    with app.extensions["container"].database.session() as session:
        reset_mfa(session, "Jane@example.com")
    assert login(client).status_code == 200


class TestStaffMustUseCodes:
    @pytest.fixture
    def settings(self, settings):
        settings.admin_mfa_required = True
        return settings

    def test_admin_routes_wait_for_a_code(self, client, admin, clock):
        refused = client.get("/api/v1/admin/products", headers=admin)
        assert (refused.status_code, refused.json["code"]) == (403, "mfa_setup_required")
        assert client.get("/api/v1/auth/me", headers=admin).json["mfa_missing"] is True

        secret = turn_on_mfa(client, admin, clock)
        clock[0] += 30
        signed_in = login(
            client, "admin@example.com", code=totp.code_at(secret, int(clock[0]) // 30)
        )
        headers = {"Authorization": f"Bearer {signed_in.json['access_token']}"}
        assert client.get("/api/v1/admin/products", headers=headers).status_code == 200
        refreshed = client.post(
            "/api/v1/auth/refresh",
            headers={"Authorization": f"Bearer {signed_in.json['refresh_token']}"},
        ).json["access_token"]
        again = client.get(
            "/api/v1/admin/products", headers={"Authorization": f"Bearer {refreshed}"}
        )
        assert again.status_code == 200  # the code stays proven across a refresh

        clock[0] += 30
        off = {"password": PASSWORD, "code": totp.code_at(secret, int(clock[0]) // 30)}
        kept = client.post("/api/v1/auth/mfa/disable", json=off, headers=headers)
        assert kept.json["code"] == "mfa_staff"

    def test_customers_are_not_asked(self, client):
        headers = register(client)
        assert client.get("/api/v1/auth/me", headers=headers).json["mfa_missing"] is False


def test_expired_tokens_and_links_are_purged(app, client):
    headers = register(client)
    client.post("/api/v1/auth/logout", headers=headers)
    container = app.extensions["container"]
    with container.database.session() as session:
        assert session.query(RevokedToken).count() == 1
        for row in [*session.query(RevokedToken), *session.query(AccountToken)]:
            row.expires_at = utcnow() - timedelta(minutes=1)
    assert container.auth_service.purge_expired() == 2
    with container.database.session() as session:
        assert session.query(RevokedToken).count() == session.query(AccountToken).count() == 0


def test_key_rotation(app, settings):
    old_key, new_key = settings.credential_encryption_key, SecretStr(Fernet.generate_key().decode())
    old = CredentialCipher(settings)
    with app.extensions["container"].database.session() as session:
        supplier = Supplier(name="s", code="s", adapter_key="mock")
        session.add(supplier)
        session.flush()
        session.add(
            SupplierCredential(supplier_id=supplier.id, name="token", ciphertext=old.encrypt("t0p"))
        )
        session.add(User(email="a@b.co", password_hash="x", totp_secret=old.encrypt("SECRET")))

    rotated = settings.model_copy(
        update={"credential_encryption_key": new_key, "credential_encryption_keys_old": old_key}
    )
    with app.extensions["container"].database.session() as session:
        assert rotate_credentials(session, CredentialCipher(rotated)) == 2
    only_new = CredentialCipher(settings.model_copy(update={"credential_encryption_key": new_key}))
    with app.extensions["container"].database.session() as session:
        assert only_new.decrypt(session.query(SupplierCredential).one().ciphertext) == "t0p"
        assert only_new.decrypt(session.query(User).one().totp_secret) == "SECRET"


def test_settings_need_one_valid_current_key(settings):
    base = settings.model_dump() | {"_env_file": None}
    for key in ("", f"{Fernet.generate_key().decode()},{Fernet.generate_key().decode()}"):
        with pytest.raises(ValidationError):
            Settings(**(base | {"credential_encryption_key": key}))
    with pytest.raises(ValidationError):
        Settings(**(base | {"credential_encryption_keys_old": "not-a-key"}))
