import html
import logging
from typing import Any, List, cast

import resend
from resend.exceptions import ResendError
from fastapi.concurrency import run_in_threadpool

from config import settings
from schemas.validators import is_valid_email

logger = logging.getLogger(__name__)

RESEND_BATCH_LIMIT = 100
APP_REVIEW_URL = "https://www.re-card.app/review"


class EmailServiceError(Exception):
    """Raised when the external email provider fails or is misconfigured."""


def build_daily_reminder_content(username: str, due_count: int) -> tuple[str, str, str]:
    """Builds (subject, html_body, text_body) for a user's daily card reminder."""
    safe_username = html.escape(username or "Kullanıcı")
    subject = f"Re-Card: Bugün tekrar etmen gereken {due_count} kartın var!"

    text_body = (
        f"Merhaba {username},\n\n"
        f"Re-Card üzerinde bugün tekrar zamanı gelmiş {due_count} kartın seni bekliyor.\n"
        f"Düzenli tekrar yaparak kelimeleri kalıcı hafızana taşıyabilirsin.\n\n"
        f"Hemen tekrar yapmaya başla: {APP_REVIEW_URL}\n\n"
        f"İyi çalışmalar,\n"
    )

    html_body = f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(subject)}</title>
</head>
<body style="margin:0;padding:0;background-color:#111827;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#111827;padding:32px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:520px;background-color:#1f2937;border:1px solid #374151;border-radius:12px;padding:32px 24px;color:#f9fafb;">
          <tr>
            <td style="font-size:22px;font-weight:700;color:#60a5fa;padding-bottom:16px;">
              Re-Card
            </td>
          </tr>
          <tr>
            <td style="font-size:18px;font-weight:600;color:#ffffff;padding-bottom:12px;">
              Merhaba {safe_username},
            </td>
          </tr>
          <tr>
            <td style="font-size:15px;line-height:1.6;color:#d1d5db;padding-bottom:24px;">
              Bugün tekrar zamanı gelmiş <strong style="color:#60a5fa;">{due_count} kartın</strong> seni bekliyor.
              Aralıklı tekrar zincirini bozmadan birkaç dakikanı ayırarak kelimeleri kalıcı hafızana taşıyabilirsin.
            </td>
          </tr>
          <tr>
            <td align="center" style="padding-bottom:24px;">
              <a href="{APP_REVIEW_URL}"
                 style="display:inline-block;background-color:#2563eb;color:#ffffff;text-decoration:none;font-weight:600;font-size:15px;padding:12px 28px;border-radius:8px;">
                Kartları Tekrar Et
              </a>
            </td>
          </tr>
          <tr>
            <td style="font-size:12px;line-height:1.5;color:#9ca3af;border-top:1px solid #374151;padding-top:16px;">
              Buton çalışmıyorsa bu bağlantıyı tarayıcına yapıştırabilirsin:<br />
              <a href="{APP_REVIEW_URL}" style="color:#60a5fa;text-decoration:underline;">{APP_REVIEW_URL}</a>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""

    return subject, html_body, text_body


async def send_daily_reminders_batch(recipients: list[dict[str, Any]]) -> int:
    """
    Sends daily reminder emails in batches of up to 100 using resend.Batch.send.
    Returns the total number of emails accepted by Resend.
    """
    if not recipients:
        return 0

    api_key = (settings.RESEND_API_KEY or "").strip()
    from_email = (settings.RESEND_FROM_EMAIL or "").strip()

    if not api_key or not from_email:
        logger.error("Resend credentials missing: RESEND_API_KEY or RESEND_FROM_EMAIL is empty.")
        raise EmailServiceError("Email service is not configured.")

    resend.api_key = api_key

    payloads: List[resend.Emails.SendParams] = []
    for user in recipients:
        email = (user.get("email") or "").strip().lower()
        if not is_valid_email(email):
            logger.warning(
                "Skipping daily reminder for user_id=%s due to invalid email format.",
                user.get("user_id"),
            )
            continue

        subject, html_body, text_body = build_daily_reminder_content(
            username=user["username"],
            due_count=user["due_count"],
        )
        payloads.append(
            cast(
                resend.Emails.SendParams,
                {
                    "from": from_email,
                    "to": [email],
                    "subject": subject,
                    "html": html_body,
                    "text": text_body,
                },
            )
        )

    if not payloads:
        return 0

    total_sent = 0
    try:
        for idx in range(0, len(payloads), RESEND_BATCH_LIMIT):
            chunk = payloads[idx : idx + RESEND_BATCH_LIMIT]
            response = await run_in_threadpool(resend.Batch.send, chunk)
            if isinstance(response, dict) and isinstance(response.get("data"), list):
                total_sent += len(response["data"])
            else:
                total_sent += len(chunk)
    except ResendError as exc:
        logger.exception("Resend Batch API error while sending daily reminders: %s", exc)
        raise EmailServiceError("Resend API failed to send batch emails.") from exc
    except Exception as exc:
        logger.exception("Unexpected error while sending daily reminders: %s", exc)
        raise EmailServiceError("Unexpected error communicating with email service.") from exc

    return total_sent
