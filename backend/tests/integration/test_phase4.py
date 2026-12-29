from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

from sqlalchemy import func, select, update

from app.core.config import get_settings
from app.core.security import decode_access_token, hash_refresh_token
from app.models import EmailToken, OAuthAccount, RefreshToken, User

AUTH = "/api/v1/auth"
ME = "/api/v1/users/me"
COOKIE = get_settings().REFRESH_COOKIE_NAME
PW = "Example passphrase 2026!"
NEW = "Another passphrase 2027!"


async def register(api, mail, *, verify=True):
    email = f"{uuid4().hex}@example.com"
    credentials = {"email": email, "password": PW}
    response = await api.post(AUTH + "/register", json={**credentials, "email": f" {email.upper()} "})
    assert response.status_code == 201, response.text
    assert response.json()["email"] == email and "password_hash" not in response.json()
    assert mail.await_args.args[:2] == (email, "verify")
    token = mail.await_args.args[2]
    if verify:
        assert (await api.post(AUTH + "/verify-email", json={"token": token})).status_code == 204
    return credentials, token


async def login(api, credentials):
    r = await api.post(AUTH + "/login", json=credentials)
    assert r.status_code == 200, r.text
    jwt = r.json()["access_token"]
    assert decode_access_token(jwt)["role"] == "user"
    assert "httponly" in r.headers["set-cookie"].lower()
    return {"Authorization": f"Bearer {jwt}"}, api.cookies[COOKIE]


async def replay(api, raw):
    return await api.post(AUTH + "/refresh", headers={"Cookie": f"{COOKIE}={raw}"})


async def test_complete_flow(api, mail, sessions):
    creds, token = await register(api, mail)
    assert (await api.post(AUTH + "/verify-email", json={"token": token})).status_code == 422
    headers, original = await login(api, creds)
    assert (await api.get(ME, headers=headers)).json()["is_verified"]
    assert (await api.post(AUTH + "/refresh")).status_code == 200
    fresh = api.cookies[COOKIE]
    assert original != fresh
    async with sessions() as db:
        old = await db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(original)))
        new = await db.get(RefreshToken, old.replaced_by_id)
        assert old.revoked_at and new.family_id == old.family_id and new.revoked_at is None
        assert new.token_hash == hash_refresh_token(fresh)
        assert await db.scalar(select(EmailToken.used_at).where(EmailToken.token_hash == hash_refresh_token(token)))
    assert (await api.post(AUTH + "/logout")).status_code == 204
    assert COOKIE not in api.cookies
    assert (await replay(api, fresh)).status_code == 401


async def test_reuse_revokes_only_affected_family(api, mail):
    creds, _ = await register(api, mail)
    _, separate = await login(api, creds)
    _, old = await login(api, creds)
    assert (await api.post(AUTH + "/refresh")).status_code == 200
    new = api.cookies[COOKIE]
    assert (await replay(api, old)).status_code == 401
    assert (await replay(api, new)).status_code == 401
    assert (await replay(api, separate)).status_code == 200


async def test_negative_and_verification(api, mail, sessions):
    creds, token = await register(api, mail, verify=False)
    assert (await api.post(AUTH + "/register", json=creds)).status_code == 409
    assert (await api.post(AUTH + "/register", json={**creds, "password": "short"})).status_code == 422
    headers, raw = await login(api, creds)
    assert (await api.patch(ME, headers=headers, json={"full_name": "Hello"})).status_code == 403
    assert (await api.get(ME)).status_code == 401
    assert (await api.get(ME, headers={"Authorization": "Bearer bad.jwt.value"})).status_code == 401
    assert (await api.post(AUTH + "/reset-password", json={"token": token, "new_password": NEW})).status_code == 422
    assert (await api.post(AUTH + "/resend-verification", headers=headers)).status_code == 202
    assert (await api.post(AUTH + "/verify-email", json={"token": token})).status_code == 422
    latest = mail.await_args.args[2]
    past = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=1)
    async with sessions() as db:
        await db.execute(update(EmailToken).where(EmailToken.token_hash == hash_refresh_token(latest)).values(expires_at=past))
        await db.execute(update(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw)).values(expires_at=past))
        await db.commit()
    assert (await api.post(AUTH + "/verify-email", json={"token": latest})).status_code == 422
    assert (await replay(api, raw)).status_code == 401


async def test_lockout(api, mail, sessions):
    creds, _ = await register(api, mail)
    missing = await api.post(AUTH + "/login", json={**creds, "email": f"{uuid4().hex}@example.org"})
    assert missing.status_code == 401
    for _ in range(get_settings().LOGIN_MAX_FAILURES):
        bad = await api.post(AUTH + "/login", json={**creds, "password": "wrong"})
        assert bad.status_code == 401
        assert bad.json()["error"]["message"] == missing.json()["error"]["message"]
    assert (await api.post(AUTH + "/login", json=creds)).status_code == 401
    async with sessions() as db:
        user = await db.scalar(select(User).where(User.email == creds["email"]))
        assert user.locked_until
        user.locked_until = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1)
        await db.commit()
    await login(api, creds)


async def test_reset_and_expiry(api, mail, sessions):
    creds, _ = await register(api, mail)
    _, one = await login(api, creds)
    _, two = await login(api, creds)
    unknown = await api.post(AUTH + "/forgot-password", json={"email": f"{uuid4().hex}@example.org"})
    assert mail.await_count == 1

    async def forgot():
        r = await api.post(AUTH + "/forgot-password", json={"email": creds["email"]})
        assert r.status_code == unknown.status_code == 202 and r.json() == unknown.json()
        assert mail.await_args.args[:2] == (creds["email"], "reset")
        return {"token": mail.await_args.args[2], "new_password": NEW}

    expired = await forgot()
    async with sessions() as db:
        await db.execute(update(EmailToken).where(EmailToken.token_hash == hash_refresh_token(expired["token"])).values(expires_at=datetime(2000, 1, 1)))
        await db.commit()
    assert (await api.post(AUTH + "/reset-password", json=expired)).status_code == 422
    payload = await forgot()
    assert (await api.post(AUTH + "/reset-password", json=payload)).status_code == 204
    assert (await api.post(AUTH + "/reset-password", json=payload)).status_code == 422
    for token in (one, two):
        assert (await replay(api, token)).status_code == 401
    assert (await api.post(AUTH + "/login", json=creds)).status_code == 401
    await login(api, {**creds, "password": NEW})


async def test_change_logout_all_and_delete(api, mail):
    creds, _ = await register(api, mail)
    for route in ("/change-password", "/logout-all"):
        _, one = await login(api, creds)
        headers, two = await login(api, creds)
        if route == "/change-password":
            body = {"current_password": PW, "new_password": NEW}
            assert (await api.post(AUTH + route, headers=headers, json={**body, "current_password": "wrong"})).status_code == 401
            creds["password"] = NEW
        else:
            body = {}
        assert (await api.post(AUTH + route, headers=headers, json=body)).status_code == 204
        for token in (one, two):
            assert (await replay(api, token)).status_code == 401
    headers, raw = await login(api, creds)
    assert (await api.delete(ME, headers=headers)).status_code == 204
    assert (await api.get(ME, headers=headers)).status_code == 401
    assert (await replay(api, raw)).status_code == 401


async def test_google_callback_repeat_login(api, sessions, monkeypatch):
    subject = uuid4().hex
    info = {"email": f"{subject}@gmail.com", "sub": subject, "email_verified": True}
    mock = AsyncMock(return_value={"id_token": "mock", "userinfo": info})
    # Mock only the provider exchange. The real account and JWT code still runs.
    from authlib.integrations.starlette_client.apps import StarletteOAuth2App

    monkeypatch.setattr(StarletteOAuth2App, "authorize_access_token", mock)
    for _ in range(2):
        assert (await api.get(AUTH + "/google/callback")).status_code == 303
        assert (await api.post(AUTH + "/refresh")).status_code == 200
    async with sessions() as db:
        assert await db.scalar(select(func.count()).select_from(OAuthAccount).where(OAuthAccount.provider_user_id == subject)) == 1
        user = await db.scalar(select(User).where(User.email == info["email"]))
        assert user.password_hash is None and user.is_verified


async def test_refresh_bad_origin(api, mail):
    creds, _ = await register(api, mail)
    await login(api, creds)
    assert (await api.post(AUTH + "/refresh", headers={"Origin": "https://other.example.com"})).status_code == 403
    assert (await api.post(AUTH + "/refresh")).status_code == 200
