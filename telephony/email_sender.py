"""Zero-cost Automatic Email Dispatch (Gmail SMTP — up to 500 free emails/day).

Sends personalized Alex Live Voice Call links automatically on CSV/Excel upload
whenever SMTP_USER and SMTP_PASSWORD (Gmail App Password) are configured.
"""
import asyncio
from email.message import EmailMessage
import smtplib
from typing import Any, Dict

from database.config import get_settings


def is_smtp_configured() -> bool:
    s = get_settings()
    return bool(s.SMTP_USER and s.SMTP_USER.strip() and s.SMTP_PASSWORD and s.SMTP_PASSWORD.strip())


def _send_smtp_sync(to_email: str, customer_name: str, talk_url: str, language: str = "Telugu") -> Dict[str, Any]:
    s = get_settings()
    msg = EmailMessage()
    msg["Subject"] = f"AIM COMPUTERS — Live AI Voice Call with Alex ({customer_name})"
    msg["From"] = f"{s.SMTP_FROM_NAME} <{s.SMTP_USER}>"
    msg["To"] = to_email

    plain = (
        f"నమస్కారం {customer_name} గారు!\n\n"
        f"AIM COMPUTERS AI Assistant అలెక్స్ (Alex) తో నేరుగా మాట్లాడటానికి క్రింది లింక్ క్లిక్ చేయండి:\n"
        f"{talk_url}\n\n"
        f"Hello {customer_name}! Tap the link above to connect directly with Alex, AI Assistant from AIM COMPUTERS.\n"
    )
    html = f"""
    <div style="font-family: Inter, Arial, sans-serif; max-width: 520px; margin: 0 auto; padding: 24px; background: #f8fafc; border-radius: 14px; border: 1px solid #e2e8f0;">
      <h2 style="color: #1e1b4b; margin-top: 0;">AIM COMPUTERS — Alex AI Voice Call</h2>
      <p style="color: #334155; font-size: 15px;">నమస్కారం <strong>{customer_name}</strong> గారు!</p>
      <p style="color: #334155; font-size: 14px; line-height: 1.6;">
        AIM COMPUTERS AI Assistant <strong>అలెక్స్ (Alex)</strong> తో నేరుగా మాట్లాడటానికి క్రింది బటన్ క్లిక్ చేయండి:
      </p>
      <p style="margin: 24px 0; text-align: center;">
        <a href="{talk_url}" style="display: inline-block; padding: 14px 28px; background: #10b981; color: #ffffff; text-decoration: none; font-weight: 700; border-radius: 999px; font-size: 15px;">
          📞 Start Live Call with Alex
        </a>
      </p>
      <p style="color: #64748b; font-size: 12px;">Or copy this link: <a href="{talk_url}">{talk_url}</a></p>
    </div>
    """
    msg.set_content(plain)
    msg.add_alternative(html, subtype="html")

    with smtplib.SMTP(s.SMTP_HOST, s.SMTP_PORT, timeout=15) as server:
        server.starttls()
        server.login(s.SMTP_USER, s.SMTP_PASSWORD)
        server.send_message(msg)

    return {"ok": True, "status": "email_sent", "message": f"Call link emailed automatically to {to_email}."}


async def send_call_link_email(to_email: str, customer_name: str, talk_url: str, language: str = "Telugu") -> Dict[str, Any]:
    if not to_email or "@" not in to_email:
        return {"ok": False, "status": "no_email", "message": "No valid email address on customer row."}
    if not is_smtp_configured():
        return {
            "ok": False,
            "status": "email_not_configured",
            "message": "Gmail SMTP Not Configured: Set SMTP_USER & SMTP_PASSWORD (Gmail App Password) in Render Environment.",
        }
    try:
        return await asyncio.to_thread(_send_smtp_sync, to_email.strip(), customer_name, talk_url, language)
    except Exception as exc:
        return {"ok": False, "status": "email_failed", "message": f"Email send error: {exc}"}
