"""Delivery of password-reset codes.

Uses send.io when SENDIO_API_KEY and SENDIO_FROM are configured. Falls back to
Resend when EMAIL_PROVIDER=resend, and otherwise writes the code to the log so
local development can complete the flow.
"""

from __future__ import annotations

import logging

import httpx
import sendio

from app.core.config import settings

logger = logging.getLogger(__name__)

_RESEND_ENDPOINT = "https://api.resend.com/emails"


async def send_password_reset_email(to_email: str, code: str, link: str) -> None:
    subject = "ctx11 password reset code"
    text = (
        f"Your ctx11 password reset code is {code}.\n\n"
        f"Reset your password here: {link}\n\n"
        f"The code expires in {settings.password_reset_code_ttl_minutes} minutes. "
        "If you did not ask for a password reset, ignore this email."
    )

    sendio_from = settings.sendio_from or settings.email_from
    if settings.sendio_api_key and sendio_from:
        sendio.api_key = settings.sendio_api_key
        try:
            await sendio.Emails.send_async(
                {
                    "from": sendio_from,
                    "to": [to_email],
                    "subject": subject,
                    "text": text,
                }
            )
        except Exception:
            logger.exception("Password reset email could not be sent via send.io")
        return

    if (
        settings.email_provider == "resend"
        and settings.resend_api_key
        and settings.email_from
    ):
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(
                    _RESEND_ENDPOINT,
                    headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                    json={
                        "from": settings.email_from,
                        "to": [to_email],
                        "subject": subject,
                        "text": text,
                    },
                )
            if response.status_code >= 400:
                logger.error(
                    "Password reset email failed with status %s", response.status_code
                )
        except httpx.HTTPError:
            logger.exception("Password reset email could not be sent")
        return

    logger.warning(
        "Password reset email not sent (EMAIL_PROVIDER not configured): to=%s code=%s link=%s",
        to_email,
        code,
        link,
    )
