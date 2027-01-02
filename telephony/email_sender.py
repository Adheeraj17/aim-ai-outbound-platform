"""Zero-cost Automatic Email Dispatch (HTTPS Port-443 Relays + Gmail SMTP IPv4 Fallback).

Note: Render Free Tier blocks outbound SMTP ports (25, 465, 587).
To keep automatic email sending 100% free ($0) on Render Free Tier, this module checks
HTTPS (port 443) transports first in priority order:
  1. EMAIL_WEBHOOK_URL — 100% Free Google Apps Script Web App on the owner's Gmail account
  2. BREVO_API_KEY     — Brevo Free Tier (300 emails/day via HTTPS API)
  3. RESEND_API_KEY    — Resend Free Tier (100 emails/day via HTTPS API)
  4. SMTP_USER/SMTP_PASSWORD — Direct Gmail SMTP IPv4 587/465 (works on localhost / non-blocked hosts)
"""
import asyncio
from email.message import EmailMessage
import smtplib
import socket
import ssl
from typing import Any, Dict, Tuple

import httpx

from database.config import get_settings


def get_email_transport_info() -> Dict[str, Any]:
    s = get_settings()
    if s.EMAIL_WEBHOOK_URL and s.EMAIL_WEBHOOK_URL.strip():
        return {
            "configured": True,
            "transport": "google_apps_script_https",
            "sender": s.SMTP_USER.strip() or "Gmail Apps Script Relay",
            "status_label": f"Free Gmail HTTPS Relay Active ({s.SMTP_USER.strip() or 'Apps Script'})",
        }
    if s.BREVO_API_KEY and s.BREVO_API_KEY.strip():
        return {
            "configured": True,
            "transport": "brevo_https",
            "sender": s.SMTP_USER.strip() or "noreply@aimcomputers.in",
            "status_label": f"Brevo Free HTTPS Email Active ({s.SMTP_USER.strip() or 'Configured'})",
        }
    if s.RESEND_API_KEY and s.RESEND_API_KEY.strip():
        return {
            "configured": True,
            "transport": "resend_https",
            "sender": s.SMTP_USER.strip() or "onboarding@resend.dev",
            "status_label": "Resend Free HTTPS Email Active",
        }
    if s.SMTP_USER and s.SMTP_USER.strip() and s.SMTP_PASSWORD and s.SMTP_PASSWORD.strip():
        return {
            "configured": True,
            "transport": "gmail_smtp",
            "sender": s.SMTP_USER.strip(),
            "status_label": f"Gmail SMTP Configured ({s.SMTP_USER.strip()})",
        }
    return {
        "configured": False,
        "transport": "none",
        "sender": None,
        "status_label": "Email Dispatch Not Configured",
    }


def is_smtp_configured() -> bool:
    """Backward-compatible helper: returns True when ANY email transport (HTTPS or SMTP) is configured."""
    return bool(get_email_transport_info()["configured"])


def _build_email_content(customer_name: str, talk_url: str) -> Tuple[str, str, str]:
    subject = f"AIM COMPUTERS — Live AI Voice Call with Alex ({customer_name})"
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
    return subject, plain, html


async def _send_via_google_apps_script(to_email: str, customer_name: str, talk_url: str) -> Dict[str, Any]:
    s = get_settings()
    subject, plain, html = _build_email_content(customer_name, talk_url)
    payload: Dict[str, Any] = {
        "to": to_email,
        "subject": subject,
        "body": plain,
        "htmlBody": html,
        "fromName": s.SMTP_FROM_NAME,
    }
    if s.EMAIL_WEBHOOK_SECRET and s.EMAIL_WEBHOOK_SECRET.strip():
        payload["secret"] = s.EMAIL_WEBHOOK_SECRET.strip()

    async with httpx.AsyncClient(follow_redirects=True, timeout=25.0) as client:
        resp = await client.post(s.EMAIL_WEBHOOK_URL.strip(), json=payload)
        if resp.status_code >= 400:
            raise RuntimeError(f"Apps Script HTTP {resp.status_code}: {resp.text[:200]}")
        try:
            data = resp.json()
            if data.get("ok") is False:
                raise RuntimeError(data.get("error") or "Apps Script returned ok=false")
        except ValueError:
            # Apps Script sometimes returns plain text "OK" or an HTML error page if auth is misconfigured
            text_lower = resp.text.lower()
            if "accounts.google.com" in text_lower or "sign in" in text_lower:
                raise RuntimeError("Apps Script Web App must be deployed with Access = 'Anyone'.")
    return {"ok": True, "status": "email_sent", "message": f"Call link emailed automatically via Gmail HTTPS Relay to {to_email}."}


async def _send_via_brevo(to_email: str, customer_name: str, talk_url: str) -> Dict[str, Any]:
    s = get_settings()
    subject, plain, html = _build_email_content(customer_name, talk_url)
    sender_email = s.SMTP_USER.strip() or "noreply@aimcomputers.in"
    payload = {
        "sender": {"name": s.SMTP_FROM_NAME, "email": sender_email},
        "to": [{"email": to_email, "name": customer_name}],
        "subject": subject,
        "htmlContent": html,
        "textContent": plain,
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": s.BREVO_API_KEY.strip(), "accept": "application/json", "content-type": "application/json"},
            json=payload,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Brevo HTTP {resp.status_code}: {resp.text[:220]}")
    return {"ok": True, "status": "email_sent", "message": f"Call link emailed automatically via Brevo HTTPS to {to_email}."}


async def _send_via_resend(to_email: str, customer_name: str, talk_url: str) -> Dict[str, Any]:
    s = get_settings()
    subject, plain, html = _build_email_content(customer_name, talk_url)
    sender_email = s.SMTP_USER.strip() if (s.SMTP_USER and not s.SMTP_USER.endswith("@gmail.com")) else "onboarding@resend.dev"
    payload = {
        "from": f"{s.SMTP_FROM_NAME} <{sender_email}>",
        "to": [to_email],
        "subject": subject,
        "html": html,
        "text": plain,
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {s.RESEND_API_KEY.strip()}", "Content-Type": "application/json"},
            json=payload,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Resend HTTP {resp.status_code}: {resp.text[:220]}")
    return {"ok": True, "status": "email_sent", "message": f"Call link emailed automatically via Resend HTTPS to {to_email}."}


def _resolve_ipv4(host: str, port: int) -> str:
    try:
        infos = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)
        if infos:
            return infos[0][4][0]
    except Exception:
        pass
    return host


def _send_smtp_sync(to_email: str, customer_name: str, talk_url: str, language: str = "Telugu") -> Dict[str, Any]:
    s = get_settings()
    subject, plain, html = _build_email_content(customer_name, talk_url)
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{s.SMTP_FROM_NAME} <{s.SMTP_USER}>"
    msg["To"] = to_email
    msg.set_content(plain)
    msg.add_alternative(html, subtype="html")

    host = s.SMTP_HOST.strip()
    port = int(s.SMTP_PORT or 587)
    ipv4 = _resolve_ipv4(host, port)
    tls_ctx = ssl.create_default_context()

    errors: list[str] = []

    # Attempt 1: IPv4 STARTTLS (port 587)
    try:
        sock = socket.create_connection((ipv4, port), timeout=12)
        server = smtplib.SMTP(timeout=12)
        server.sock = sock
        server.file = sock.makefile("rb")
        server._host = host
        server.getreply()
        server.ehlo()
        server.starttls(context=tls_ctx)
        server.ehlo()
        server.login(s.SMTP_USER, s.SMTP_PASSWORD)
        server.send_message(msg)
        server.quit()
        return {"ok": True, "status": "email_sent", "message": f"Call link emailed automatically to {to_email}."}
    except Exception as exc:
        errors.append(f"port {port}: {exc}")

    # Attempt 2: IPv4 Direct SSL (port 465)
    try:
        raw_sock = socket.create_connection((ipv4, 465), timeout=12)
        ssl_sock = tls_ctx.wrap_socket(raw_sock, server_hostname=host)
        server = smtplib.SMTP_SSL(timeout=12)
        server.sock = ssl_sock
        server.file = ssl_sock.makefile("rb")
        server._host = host
        server.getreply()
        server.ehlo()
        server.login(s.SMTP_USER, s.SMTP_PASSWORD)
        server.send_message(msg)
        server.quit()
        return {"ok": True, "status": "email_sent", "message": f"Call link emailed automatically to {to_email}."}
    except Exception as exc:
        errors.append(f"port 465: {exc}")

    raise RuntimeError(
        " | ".join(errors)
        + " (Render Free Tier blocks outbound SMTP ports 465/587 — set free HTTPS EMAIL_WEBHOOK_URL or BREVO_API_KEY in Render Environment)"
    )


async def send_call_link_email(to_email: str, customer_name: str, talk_url: str, language: str = "Telugu") -> Dict[str, Any]:
    if not to_email or "@" not in to_email:
        return {"ok": False, "status": "no_email", "message": "No valid email address on customer row."}

    info = get_email_transport_info()
    if not info["configured"]:
        return {
            "ok": False,
            "status": "email_not_configured",
            "message": "Email Dispatch Not Configured: Set EMAIL_WEBHOOK_URL (Free Google Apps Script) or BREVO_API_KEY in Render Environment.",
        }

    transport = info["transport"]
    try:
        if transport == "google_apps_script_https":
            return await _send_via_google_apps_script(to_email.strip(), customer_name, talk_url)
        if transport == "brevo_https":
            return await _send_via_brevo(to_email.strip(), customer_name, talk_url)
        if transport == "resend_https":
            return await _send_via_resend(to_email.strip(), customer_name, talk_url)
        return await asyncio.to_thread(_send_smtp_sync, to_email.strip(), customer_name, talk_url, language)
    except Exception as exc:
        return {"ok": False, "status": "email_failed", "message": f"Email send error: {exc}"}
