import asyncio
from unittest.mock import patch

import pytest
from resend.exceptions import ResendError

from services import email_service
from services.email_service import (
    APP_REVIEW_URL,
    EmailServiceError,
    build_daily_reminder_content,
    send_daily_reminders_batch,
)


class TestBuildDailyReminderContent:
    def test_builds_subject_html_and_text(self):
        subject, html_body, text_body = build_daily_reminder_content("samet", 7)
        assert "7 kartın var" in subject
        assert "Merhaba samet," in html_body
        assert "7 kartın" in html_body
        assert APP_REVIEW_URL in html_body
        assert "Merhaba samet," in text_body
        assert APP_REVIEW_URL in text_body

    def test_escapes_html_in_username_and_handles_empty(self):
        _, html_body, _ = build_daily_reminder_content("<script>alert(1)</script>", 2)
        assert "<script>" not in html_body
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_body

        _, fallback_html, _ = build_daily_reminder_content("", 1)
        assert "Merhaba Kullanıcı," in fallback_html


class TestSendDailyRemindersBatch:
    def test_empty_recipients_returns_zero(self):
        assert asyncio.run(send_daily_reminders_batch([])) == 0

    def test_missing_credentials_raises_error(self, monkeypatch):
        monkeypatch.setattr(email_service.settings, "RESEND_API_KEY", "")
        with pytest.raises(EmailServiceError, match="not configured"):
            asyncio.run(
                send_daily_reminders_batch(
                    [{"user_id": 1, "username": "u", "email": "u@example.com", "due_count": 1}]
                )
            )

    def test_skips_invalid_emails_and_returns_zero_if_none_valid(self, monkeypatch):
        monkeypatch.setattr(email_service.settings, "RESEND_API_KEY", "re_test")
        monkeypatch.setattr(email_service.settings, "RESEND_FROM_EMAIL", "Re-Card <noreply@re-card.app>")

        with patch("services.email_service.resend.Batch.send") as mock_send:
            result = asyncio.run(
                send_daily_reminders_batch(
                    [
                        {"user_id": 1, "username": "bad1", "email": "invalid-email", "due_count": 3},
                        {"user_id": 2, "username": "bad2", "email": "Name <a@b.com>", "due_count": 2},
                    ]
                )
            )
        assert result == 0
        mock_send.assert_not_called()

    def test_sends_valid_recipients_in_chunks(self, monkeypatch):
        monkeypatch.setattr(email_service.settings, "RESEND_API_KEY", "re_test")
        monkeypatch.setattr(email_service.settings, "RESEND_FROM_EMAIL", "Re-Card <noreply@re-card.app>")
        monkeypatch.setattr(email_service, "RESEND_BATCH_LIMIT", 2)

        recipients = [
            {"user_id": 1, "username": "u1", "email": "U1@Example.com", "due_count": 2},
            {"user_id": 2, "username": "u2", "email": "bad-email", "due_count": 4},
            {"user_id": 3, "username": "u3", "email": "u3@example.com", "due_count": 5},
            {"user_id": 4, "username": "u4", "email": "u4@example.com", "due_count": 1},
        ]

        def fake_batch_send(chunk):
            return {"data": [{"id": f"email-{i}"} for i in range(len(chunk))]}

        with patch("services.email_service.resend.Batch.send", side_effect=fake_batch_send) as mock_send:
            total = asyncio.run(send_daily_reminders_batch(recipients))

        assert total == 3
        assert mock_send.call_count == 2
        first_chunk = mock_send.call_args_list[0].args[0]
        second_chunk = mock_send.call_args_list[1].args[0]
        assert len(first_chunk) == 2
        assert first_chunk[0]["to"] == ["u1@example.com"]
        assert len(second_chunk) == 1
        assert second_chunk[0]["to"] == ["u4@example.com"]

    def test_wraps_resend_error_into_email_service_error(self, monkeypatch):
        monkeypatch.setattr(email_service.settings, "RESEND_API_KEY", "re_test")
        monkeypatch.setattr(email_service.settings, "RESEND_FROM_EMAIL", "Re-Card <noreply@re-card.app>")

        resend_exc = ResendError(
            code=500,
            error_type="internal_server_error",
            message="Resend failure",
            suggested_action="retry",
        )
        with patch("services.email_service.resend.Batch.send", side_effect=resend_exc):
            with pytest.raises(EmailServiceError, match="Resend API failed"):
                asyncio.run(
                    send_daily_reminders_batch(
                        [{"user_id": 1, "username": "u1", "email": "u1@example.com", "due_count": 2}]
                    )
                )

    def test_wraps_unexpected_error_into_email_service_error(self, monkeypatch):
        monkeypatch.setattr(email_service.settings, "RESEND_API_KEY", "re_test")
        monkeypatch.setattr(email_service.settings, "RESEND_FROM_EMAIL", "Re-Card <noreply@re-card.app>")

        with patch("services.email_service.resend.Batch.send", side_effect=RuntimeError("network down")):
            with pytest.raises(EmailServiceError, match="Unexpected error"):
                asyncio.run(
                    send_daily_reminders_batch(
                        [{"user_id": 1, "username": "u1", "email": "u1@example.com", "due_count": 2}]
                    )
                )
