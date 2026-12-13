from datetime import datetime, timedelta, timezone

from crud import crud_flashcard, crud_progress
from routers.auth import create_access_token
from schemas import CardBase, ProgressBase


class TestRootAndAuthRouter:
    def test_root_endpoint(self, client):
        res = client.get("/")
        assert res.status_code == 200
        assert res.json() == {"message": "Re-Card Backend is running"}

    def test_register_success(self, client):
        res = client.post(
            "/api/v2/auth/register",
            json={
                "username": "newuser",
                "password": "Password123",
                "email": "  NewUser@Example.COM ",
            },
        )
        assert res.status_code == 201
        data = res.json()
        assert data["username"] == "newuser"
        assert data["email"] == "newuser@example.com"
        assert "id" in data
        assert "created_at" in data

    def test_register_duplicate_username_returns_400(self, client, test_user):
        res = client.post(
            "/api/v2/auth/register",
            json={"username": test_user.username, "password": "Password123"},
        )
        assert res.status_code == 400
        assert res.json()["detail"] == "user already exist"

    def test_register_duplicate_email_returns_400(self, client, test_user):
        res = client.post(
            "/api/v2/auth/register",
            json={
                "username": "unique_user",
                "password": "Password123",
                "email": test_user.email.upper(),
            },
        )
        assert res.status_code == 400
        assert res.json()["detail"] == "email already exist"

    def test_register_invalid_password_returns_422(self, client):
        res = client.post(
            "/api/v2/auth/register",
            json={"username": "validuser", "password": "short"},
        )
        assert res.status_code == 422

    def test_login_success_and_invalid_credentials(self, client, test_user):
        ok = client.post(
            "/api/v2/auth/login",
            data={"username": "testuser", "password": "Password123"},
        )
        assert ok.status_code == 200
        body = ok.json()
        assert body["token_type"] == "bearer"
        assert isinstance(body["access_token"], str) and len(body["access_token"]) > 0

        wrong_pw = client.post(
            "/api/v2/auth/login",
            data={"username": "testuser", "password": "WrongPassword1"},
        )
        assert wrong_pw.status_code == 401

        missing_user = client.post(
            "/api/v2/auth/login",
            data={"username": "ghost", "password": "Password123"},
        )
        assert missing_user.status_code == 401

    def test_auth_token_validation_errors(self, client):
        # Missing token
        assert client.get("/api/v2/users/me/stats").status_code == 401

        # Malformed token
        assert (
            client.get(
                "/api/v2/users/me/stats",
                headers={"Authorization": "Bearer not-a-valid-jwt"},
            ).status_code
            == 401
        )

        # Expired token
        expired = create_access_token(
            data={"sub": "testuser"},
            expires_delta=timedelta(minutes=-5),
        )
        assert (
            client.get(
                "/api/v2/users/me/stats",
                headers={"Authorization": f"Bearer {expired}"},
            ).status_code
            == 401
        )

        # Valid token for non-existent user
        ghost_token = create_access_token(data={"sub": "deleted_user"})
        assert (
            client.get(
                "/api/v2/users/me/stats",
                headers={"Authorization": f"Bearer {ghost_token}"},
            ).status_code
            == 401
        )


class TestUsersRouter:
    def test_get_my_stats(self, client, db_session, test_user, auth_headers):
        now = datetime.now(timezone.utc)
        c1 = crud_flashcard.create_flashcard(
            db_session, CardBase(word="one", translation="bir"), test_user.id
        )
        c2 = crud_flashcard.create_flashcard(
            db_session, CardBase(word="two", translation="iki"), test_user.id
        )
        crud_flashcard.create_flashcard(
            db_session, CardBase(word="three", translation="uc"), test_user.id
        )

        crud_progress.create_or_update_progress(
            db_session,
            test_user.id,
            c1.id,
            ProgressBase(
                iterations=1, interval=1, ease_factor=2.5, status="learning", next_review_date=now
            ),
        )
        crud_progress.create_or_update_progress(
            db_session,
            test_user.id,
            c2.id,
            ProgressBase(
                iterations=6, interval=45, ease_factor=2.6, status="mastered", next_review_date=now
            ),
        )

        res = client.get("/api/v2/users/me/stats", headers=auth_headers)
        assert res.status_code == 200
        assert res.json() == {
            "username": "testuser",
            "email": "testuser@example.com",
            "total_cards_count": 3,
            "studied_cards_count": 1,
            "learned_cards_count": 1,
        }

    def test_update_my_email_success_clear_and_conflict(
        self, client, test_user, other_user, auth_headers
    ):
        # Update to a new email
        res = client.patch(
            "/api/v2/users/me/email",
            json={"email": "  NewMail@Example.com "},
            headers=auth_headers,
        )
        assert res.status_code == 200
        assert res.json() == {"username": "testuser", "email": "newmail@example.com"}

        # Idempotent update with own email succeeds
        same = client.patch(
            "/api/v2/users/me/email",
            json={"email": "newmail@example.com"},
            headers=auth_headers,
        )
        assert same.status_code == 200

        # Conflict with another user's email
        conflict = client.patch(
            "/api/v2/users/me/email",
            json={"email": other_user.email},
            headers=auth_headers,
        )
        assert conflict.status_code == 400
        assert conflict.json()["detail"] == "email already exist"

        # Clear email with empty string
        cleared = client.patch(
            "/api/v2/users/me/email",
            json={"email": "   "},
            headers=auth_headers,
        )
        assert cleared.status_code == 200
        assert cleared.json()["email"] is None

        # Invalid email format returns 422
        invalid = client.patch(
            "/api/v2/users/me/email",
            json={"email": "bad-email"},
            headers=auth_headers,
        )
        assert invalid.status_code == 422
