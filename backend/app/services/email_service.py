import logging
import smtplib
from email.message import EmailMessage
import httpx
from app.config import get_settings

logger = logging.getLogger(__name__)


class EmailDeliveryError(Exception):
    """Raised when email delivery is not configured or fails."""


def build_otp_email_content(
    *,
    purpose: str,
    otp_code: str,
    recipient_name: str,
    expiry_minutes: int = 5,
) -> tuple[str, str, str]:
    """Return (subject, plain_text_body, html_body) for an OTP email."""
    greeting_name = recipient_name.strip() or "there"
    if purpose == "email_verification":
        subject = "Verify your Twiggy Genie email address"
        headline = "Verify your email"
        intro = (
            "Thank you for registering with Twiggy Genie. Use the six-digit "
            "verification code below to activate your account."
        )
    else:
        subject = "Reset your Twiggy Genie password"
        headline = "Password reset code"
        intro = (
            "We received a request to reset your Twiggy Genie password. Use "
            "the six-digit code below to continue."
        )

    text_body = (
        f"Hi {greeting_name},\n\n"
        f"{intro}\n\n"
        f"Your code: {otp_code}\n"
        f"This code expires in {expiry_minutes} minutes and can only be used once.\n\n"
        f"If you did not request this, you can safely ignore this email.\n\n"
        f"— Twiggy Genie\n"
    )

    html_body = f"""\
<!doctype html>
<html>
  <body style="margin:0;padding:24px;background-color:#F4F7F2;font-family:Inter,Arial,sans-serif;color:#242B27;">
    <table width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;margin:0 auto;background:#FFFFFF;border:1px solid #DCE4DE;border-radius:16px;overflow:hidden;">
      <tr>
        <td style="background:#123D2D;padding:20px 24px;color:#FFFFFF;">
          <div style="font-size:18px;font-weight:700;">Twiggy Genie</div>
          <div style="font-size:12px;opacity:0.85;">Your food. Your preferences. Your AI.</div>
        </td>
      </tr>
      <tr>
        <td style="padding:24px;">
          <h1 style="margin:0 0 12px;font-size:20px;color:#123D2D;">{headline}</h1>
          <p style="margin:0 0 18px;font-size:14px;line-height:1.5;color:#242B27;">
            Hi {greeting_name},<br /><br />{intro}
          </p>
          <div style="background:#E8F6EE;border:1px solid #BFE6CF;border-radius:12px;padding:16px;text-align:center;margin:0 0 18px;">
            <span style="font-size:28px;font-weight:700;letter-spacing:6px;color:#123D2D;">{otp_code}</span>
          </div>
          <p style="margin:0 0 8px;font-size:13px;color:#727C75;">
            This code expires in <strong>{expiry_minutes} minutes</strong> and can only be used once.
          </p>
          <p style="margin:0;font-size:13px;color:#727C75;">
            If you did not request this, you can safely ignore this email.
          </p>
        </td>
      </tr>
    </table>
  </body>
</html>
"""
    return subject, text_body, html_body


def _send_via_brevo(
    *,
    api_key: str,
    from_email: str,
    from_name: str,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
) -> None:
    """Send an email over HTTPS using the Brevo transactional email API."""
    if not api_key or not from_email:
        raise EmailDeliveryError(
            "Brevo email delivery is not configured. Set BREVO_API_KEY and SMTP_FROM_EMAIL."
        )
    try:
        response = httpx.post(
            "https://api.brevo.com/v3/smtp/email",
            headers={"api-key": api_key, "Content-Type": "application/json"},
            json={
                "sender": {"name": from_name, "email": from_email},
                "to": [{"email": to_email}],
                "subject": subject,
                "textContent": text_body,
                "htmlContent": html_body,
            },
            timeout=10.0,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.error("Brevo email delivery failed (to=%s): %s", to_email, exc)
        raise EmailDeliveryError("Failed to deliver email via Brevo API.") from exc


def _send_via_resend(
    *,
    api_key: str,
    from_email: str,
    from_name: str,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
) -> None:
    """Send an email over HTTPS using the Resend email API."""
    if not api_key or not from_email:
        raise EmailDeliveryError(
            "Resend email delivery is not configured. Set RESEND_API_KEY and SMTP_FROM_EMAIL."
        )
    try:
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": f"{from_name} <{from_email}>",
                "to": [to_email],
                "subject": subject,
                "text": text_body,
                "html": html_body,
            },
            timeout=10.0,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.error("Resend email delivery failed (to=%s): %s", to_email, exc)
        raise EmailDeliveryError("Failed to deliver email via Resend API.") from exc


def _try_https_fallback(
    *,
    settings,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
) -> bool:
    """Attempt HTTPS email delivery if Brevo or Resend is configured."""
    if settings.brevo_api_key and settings.smtp_from_email:
        _send_via_brevo(
            api_key=settings.brevo_api_key,
            from_email=settings.smtp_from_email,
            from_name=settings.smtp_from_name,
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
        return True
    if settings.resend_api_key and settings.smtp_from_email:
        _send_via_resend(
            api_key=settings.resend_api_key,
            from_email=settings.smtp_from_email,
            from_name=settings.smtp_from_name,
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
        return True
    return False


def send_email(
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: str,
) -> None:
    """Send an email via SMTP, HTTPS email API (Brevo/Resend), or local dev console."""
    settings = get_settings()

    if settings.email_transport == "console" and settings.app_env == "development":
        print(f"[DEV CONSOLE EMAIL] To={to_email} | Subject={subject}\n{text_body}")
        return

    if settings.email_transport == "brevo":
        _send_via_brevo(
            api_key=settings.brevo_api_key,
            from_email=settings.smtp_from_email,
            from_name=settings.smtp_from_name,
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
        return

    if settings.email_transport == "resend":
        _send_via_resend(
            api_key=settings.resend_api_key,
            from_email=settings.smtp_from_email,
            from_name=settings.smtp_from_name,
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )
        return

    if not settings.smtp_host or not settings.smtp_from_email:
        if _try_https_fallback(
            settings=settings,
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        ):
            return
        raise EmailDeliveryError(
            "Email delivery is not configured. Set SMTP_HOST, SMTP_PORT, "
            "SMTP_USERNAME, SMTP_PASSWORD, and SMTP_FROM_EMAIL."
        )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{settings.smtp_from_name} <{settings.smtp_from_email}>"
    msg["To"] = to_email
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    try:
        smtp_cls = smtplib.SMTP_SSL if settings.smtp_port == 465 else smtplib.SMTP
        with smtp_cls(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            if settings.smtp_port != 465 and settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_username and settings.smtp_password:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        logger.error(
            "SMTP email delivery failed (host=%s, port=%s, to=%s): %s",
            settings.smtp_host,
            settings.smtp_port,
            to_email,
            exc,
        )
        if _try_https_fallback(
            settings=settings,
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        ):
            return
        if isinstance(exc, smtplib.SMTPAuthenticationError):
            raise EmailDeliveryError(
                "SMTP authentication failed. Check SMTP_USERNAME and SMTP_PASSWORD."
            ) from exc
        raise EmailDeliveryError(
            "Failed to deliver email via SMTP. Outbound SMTP may be blocked by the host."
        ) from exc
