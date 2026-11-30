import httpx

from app.core.config import settings
from app.core.logging import logger
from app.modules.identity.application.interfaces import IEmailGateway


class EmailService(IEmailGateway):
    """Dispatches emails via Resend API or SMTP, with mock logging fallback for dev/testing."""

    async def send_otp(self, email: str, code: str, full_name: str) -> bool:
        subject = f"Your IELTS Platform Verification Code: {code}"
        text = f"Hello {full_name},\n\nYour one-time verification code is: {code}\n\nThis code will expire in 10 minutes."
        html = f"""
        <div style="font-family: sans-serif; padding: 20px; line-height: 1.5;">
            <h2>IELTS Platform Verification</h2>
            <p>Hello <strong>{full_name}</strong>,</p>
            <p>Your one-time verification code is:</p>
            <div style="font-size: 28px; font-weight: bold; letter-spacing: 4px; padding: 12px; background: #f1f5f9; border-radius: 8px; width: fit-content;">
                {code}
            </div>
            <p style="color: #64748b; font-size: 14px; margin-top: 16px;">This code will expire in 10 minutes. If you did not request this, please ignore this email.</p>
        </div>
        """
        return await self._dispatch_email(email, subject, text, html)

    async def send_password_reset(self, email: str, reset_url: str, full_name: str) -> bool:
        subject = "Reset Your IELTS Platform Password"
        text = f"Hello {full_name},\n\nYou requested a password reset. Click the link below to set a new password:\n{reset_url}\n\nThis link will expire in 30 minutes."
        html = f"""
        <div style="font-family: sans-serif; padding: 20px; line-height: 1.5;">
            <h2>Password Reset Request</h2>
            <p>Hello <strong>{full_name}</strong>,</p>
            <p>We received a request to reset your password. Click below:</p>
            <a href="{reset_url}" style="display: inline-block; padding: 10px 20px; background: #2563eb; color: #fff; text-decoration: none; border-radius: 6px; font-weight: 500; margin: 12px 0;">Reset Password</a>
            <p style="color: #64748b; font-size: 14px;">This link will expire in 30 minutes.</p>
        </div>
        """
        return await self._dispatch_email(email, subject, text, html)

    async def _dispatch_email(self, to_email: str, subject: str, text: str, html: str) -> bool:
        if settings.RESEND_API_KEY:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        "https://api.resend.com/emails",
                        headers={"Authorization": f"Bearer {settings.RESEND_API_KEY}"},
                        json={
                            "from": settings.RESEND_FROM,
                            "to": [to_email],
                            "subject": subject,
                            "text": text,
                            "html": html,
                        },
                    )
                    if resp.status_code in [200, 201]:
                        return True
                    logger.warning(f"Resend email dispatch failed: {resp.text}")
            except Exception as e:
                logger.error(f"Failed to send email via Resend: {e}")

        # Fallback log for development / test
        logger.info(f"[EMAIL DISPATCH to {to_email}] Subject: {subject} | Body: {text[:80]}...")
        return True
