from unittest.mock import AsyncMock, patch

from services.email_service import EmailServiceError


class TestReviewRouter:
    def test_review_lifecycle_and_endpoints(self, client, auth_headers):
        card = client.post(
            "/api/v2/cards",
            json={"word": "ubiquitous", "translation": "her yerde bulunan"},
            headers=auth_headers,
        ).json()
        card_id = card["id"]

        # Before studying: card is due, progress returns 404
        due_before = client.get("/api/v2/reviews/due", headers=auth_headers)
        assert due_before.status_code == 200
        assert [c["id"] for c in due_before.json()] == [card_id]

        assert client.get(f"/api/v2/reviews/progress/{card_id}", headers=auth_headers).status_code == 404

        # Submit first review (grade 3 -> iterations=1, interval=1, next_review_date=tomorrow)
        review1 = client.put(
            "/api/v2/reviews",
            json={"card_id": card_id, "grade": 3},
            headers=auth_headers,
        )
        assert review1.status_code == 200
        p1 = review1.json()
        assert p1["card_id"] == card_id
        assert p1["iterations"] == 1
        assert p1["interval"] == 1
        assert p1["status"] == "learning"
        assert p1["last_reviewed_at"] is not None

        # Now progress exists and appears in library, and card is no longer due today
        prog = client.get(f"/api/v2/reviews/progress/{card_id}", headers=auth_headers)
        assert prog.status_code == 200
        assert prog.json()["iterations"] == 1

        library = client.get("/api/v2/reviews/library", headers=auth_headers)
        assert library.status_code == 200
        assert len(library.json()) == 1

        due_after = client.get("/api/v2/reviews/due", headers=auth_headers)
        assert due_after.status_code == 200
        assert due_after.json() == []

        due_progress = client.get("/api/v2/reviews/due-progress", headers=auth_headers)
        assert due_progress.status_code == 200
        assert due_progress.json() == []

        # Submit second review (grade 3 -> iterations=2, interval=3)
        review2 = client.put(
            "/api/v2/reviews",
            json={"card_id": card_id, "grade": 3},
            headers=auth_headers,
        )
        assert review2.status_code == 200
        assert review2.json()["iterations"] == 2
        assert review2.json()["interval"] == 3

    def test_submit_review_nonexistent_card_returns_404(self, client, auth_headers):
        res = client.put(
            "/api/v2/reviews",
            json={"card_id": 99999, "grade": 3},
            headers=auth_headers,
        )
        assert res.status_code == 404
        assert res.json()["detail"] == "Flashcard not found"


class TestNotificationsRouter:
    def test_daily_reminders_rejects_missing_or_invalid_api_key(self, client):
        assert client.post("/api/v2/notifications/daily-reminders").status_code == 401
        assert (
            client.post(
                "/api/v2/notifications/daily-reminders",
                headers={"X-API-Key": "wrong-key"},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v2/notifications/daily-reminders",
                headers={"Authorization": "Bearer wrong-key"},
            ).status_code
            == 401
        )

    def test_daily_reminders_dry_run_accepts_x_api_key_and_bearer(
        self, client, auth_headers
    ):
        # Create an unstudied card for test_user so they have 1 due card
        client.post(
            "/api/v2/cards",
            json={"word": "hello", "translation": "merhaba"},
            headers=auth_headers,
        )

        with patch(
            "routers.notifications.send_daily_reminders_batch", new_callable=AsyncMock
        ) as mock_send:
            res_header = client.post(
                "/api/v2/notifications/daily-reminders",
                json={"dry_run": True},
                headers={"X-API-Key": "test-cron-api-key"},
            )
            res_bearer = client.post(
                "/api/v2/notifications/daily-reminders",
                json={"dry_run": True},
                headers={"Authorization": "Bearer test-cron-api-key"},
            )

        assert res_header.status_code == 200
        assert res_header.json()["dry_run"] is True
        assert res_header.json()["emails_sent"] == 1

        assert res_bearer.status_code == 200
        assert res_bearer.json()["emails_sent"] == 1
        mock_send.assert_not_awaited()

    def test_daily_reminders_sends_emails_when_not_dry_run(self, client, auth_headers):
        client.post(
            "/api/v2/cards",
            json={"word": "world", "translation": "dunya"},
            headers=auth_headers,
        )

        mock_send = AsyncMock(return_value=1)
        with patch("routers.notifications.send_daily_reminders_batch", mock_send):
            res = client.post(
                "/api/v2/notifications/daily-reminders",
                json={"dry_run": False},
                headers={"X-API-Key": "test-cron-api-key"},
            )

        assert res.status_code == 200
        assert res.json() == {
            "status": "success",
            "message": "Daily reminder emails processed.",
            "emails_sent": 1,
            "dry_run": False,
        }
        mock_send.assert_awaited_once()

    def test_daily_reminders_returns_500_on_email_service_error(self, client, auth_headers):
        client.post(
            "/api/v2/cards",
            json={"word": "fail", "translation": "hata"},
            headers=auth_headers,
        )

        mock_send = AsyncMock(side_effect=EmailServiceError("boom"))
        with patch("routers.notifications.send_daily_reminders_batch", mock_send):
            res = client.post(
                "/api/v2/notifications/daily-reminders",
                headers={"X-API-Key": "test-cron-api-key"},
            )

        assert res.status_code == 500
        assert res.json()["detail"] == "Failed to send emails due to external service error."
