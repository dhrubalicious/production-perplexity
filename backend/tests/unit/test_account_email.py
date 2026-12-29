from unittest.mock import AsyncMock

import pytest

from app.services import email_service


@pytest.mark.parametrize(("purpose", "path"), [("verify", "verify-email"), ("reset", "reset-password")])
async def test_mail_content(monkeypatch, purpose, path):
    send = AsyncMock()
    monkeypatch.setattr(email_service.aiosmtplib, "send", send)
    await email_service.send_email("recipient@example.com", purpose, "dummy-token")
    message = send.await_args.args[0]
    assert message["To"] == "recipient@example.com"
    for subtype in ("plain", "html"):
        assert f"/{path}#token=dummy-token" in message.get_body(preferencelist=(subtype,)).get_content()
