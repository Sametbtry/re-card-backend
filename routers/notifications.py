import secrets
from typing import Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Security, status
from fastapi.concurrency import run_in_threadpool
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from config import settings
from crud import crud_progress
from database import get_db
from schemas import DailyReminderRequest, DailyReminderResponse
from services.email_service import EmailServiceError, send_daily_reminders_batch

router = APIRouter()

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_cron_api_key(
    x_api_key: Optional[str] = Security(api_key_header),
    authorization: Optional[str] = Header(default=None),
) -> str:
    expected_key = (settings.CRON_API_KEY or "").strip()

    provided_key: Optional[str] = None
    if x_api_key:
        provided_key = x_api_key.strip()
    elif authorization and authorization.lower().startswith("bearer "):
        provided_key = authorization[7:].strip()

    if (
        not expected_key
        or not provided_key
        or not secrets.compare_digest(provided_key, expected_key)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
        )

    return provided_key


@router.post(
    "/daily-reminders",
    response_model=DailyReminderResponse,
    status_code=status.HTTP_200_OK,
    summary="Triggers daily card review reminder emails for users with due cards",
    responses={
        401: {"description": "Invalid or missing API key."},
        500: {"description": "Failed to send emails due to external service error."},
    },
)
async def trigger_daily_reminders(
    payload: Optional[DailyReminderRequest] = Body(default=None),
    db: Session = Depends(get_db),
    _: str = Depends(verify_cron_api_key),
) -> DailyReminderResponse:
    dry_run = payload.dry_run if payload is not None else False

    recipients = await run_in_threadpool(crud_progress.get_users_with_due_cards, db)

    if dry_run:
        return DailyReminderResponse(
            status="success",
            message="Daily reminder dry run completed. No emails were sent.",
            emails_sent=len(recipients),
            dry_run=True,
        )

    try:
        sent_count = await send_daily_reminders_batch(recipients)
    except EmailServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send emails due to external service error.",
        ) from exc

    return DailyReminderResponse(
        status="success",
        message="Daily reminder emails processed.",
        emails_sent=sent_count,
        dry_run=False,
    )
