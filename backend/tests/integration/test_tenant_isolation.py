"""Reuse assert_tenant_isolation for each future user-owned API."""

from fastapi import Depends
from sqlalchemy import select

from app.api.deps import require_admin
from app.models import User

from .test_phase4 import ME, login, register


async def assert_tenant_isolation(api, *, owner, outsider, resource_url, absent_url, patch):
    """Use for a detail endpoint supporting GET, PATCH and DELETE."""
    original = await api.get(resource_url, headers=owner)
    assert original.status_code == 200
    for method in ("GET", "PATCH", "DELETE"):
        kwargs = {"json": patch} if method == "PATCH" else {}
        for url in (resource_url, absent_url):
            response = await api.request(method, url, headers=outsider, **kwargs)
            assert response.status_code == 404
    after = await api.get(resource_url, headers=owner)
    assert after.status_code == 200 and after.json() == original.json()


async def test_me_is_scoped_to_caller(api, mail):
    a, _ = await register(api, mail)
    b, _ = await register(api, mail)
    first, _ = await login(api, a)
    second, _ = await login(api, b)
    original = (await api.get(ME, headers=second)).json()
    assert original["email"] == b["email"]
    for field in ("user_id", "id", "role", "is_verified"):
        assert (await api.patch(ME, headers=first, json={field: original["id"]})).status_code == 422
    result = await api.patch(ME, headers=first, json={"full_name": "Changed"})
    assert result.json()["full_name"] == "Changed" and result.json()["email"] == a["email"]
    assert (await api.delete(ME, headers=first)).status_code == 204
    assert (await api.get(ME, headers=second)).json() == original


async def test_admin_uses_current_db_role(api, mail, sessions, api_application):
    @api_application.get("/_test/admin", dependencies=[Depends(require_admin)])
    async def check_admin():
        return {"ok": True}

    creds, _ = await register(api, mail)
    headers, _ = await login(api, creds)
    assert (await api.get("/_test/admin", headers=headers)).status_code == 403
    async with sessions() as db:
        user = await db.scalar(select(User).where(User.email == creds["email"]))
        user.role = "admin"
        await db.commit()
    assert (await api.get("/_test/admin", headers=headers)).status_code == 200


async def test_token_ownership(sessions, api, mail):
    from datetime import UTC, datetime
    from uuid import UUID

    from app.core.security import hash_refresh_token
    from app.repositories.email_token_repository import EmailTokenRepository
    from app.repositories.refresh_token_repository import RefreshTokenRepository

    a, _ = await register(api, mail)
    b, verify_b = await register(api, mail, verify=False)
    headers, _ = await login(api, a)
    a_id = UUID((await api.get(ME, headers=headers)).json()["id"])
    _, raw_b = await login(api, b)
    async with sessions() as db:
        now = datetime.now(UTC).replace(tzinfo=None)
        repo = RefreshTokenRepository(db)
        assert await repo.lock(a_id, hash_refresh_token(raw_b)) is None
        assert not await EmailTokenRepository(db).consume(a_id, "verify", hash_refresh_token(verify_b), now)
        await repo.revoke(a_id, now)
        await db.commit()
    assert (await api.post("/api/v1/auth/verify-email", json={"token": verify_b})).status_code == 204
    assert (await api.post("/api/v1/auth/refresh")).status_code == 200
