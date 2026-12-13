from datetime import datetime, timedelta, timezone

from crud import crud_flashcard, crud_progress, crud_user
from schemas import CardBase, CardUpdate, ProgressBase, UserCreate


class TestCrudUser:
    def test_create_and_verify_user(self, db_session):
        user = crud_user.create_user(
            db_session,
            UserCreate(username="alice", password="Password1", email="Alice@Example.com"),
        )
        assert user.id is not None
        assert user.username == "alice"
        assert user.email == "alice@example.com"
        assert user.password_hash != "Password1"
        assert crud_user.verify_password("Password1", user.password_hash) is True
        assert crud_user.verify_password("WrongPass1", user.password_hash) is False

    def test_get_user_by_username_and_email_case_insensitive(self, db_session, test_user):
        assert crud_user.get_user_by_username(db_session, "testuser").id == test_user.id
        assert crud_user.get_user_by_username(db_session, "missing") is None
        assert crud_user.get_user_by_email(db_session, "  TESTUSER@EXAMPLE.COM ").id == test_user.id
        assert crud_user.get_user_by_email(db_session, "unknown@example.com") is None

    def test_update_user_email(self, db_session, test_user):
        updated = crud_user.update_user_email(db_session, test_user, "updated@example.com")
        assert updated.email == "updated@example.com"
        cleared = crud_user.update_user_email(db_session, test_user, None)
        assert cleared.email is None


class TestCrudFlashcard:
    def test_escape_like_escapes_special_characters(self):
        assert crud_flashcard._escape_like(r"100%_test\val") == r"100\%\_test\\val"

    def test_create_get_update_delete_flashcard(self, db_session, test_user):
        card = crud_flashcard.create_flashcard(
            db_session,
            CardBase(word="apple", translation="elma", is_public=True),
            user_id=test_user.id,
        )
        assert card.id is not None
        assert crud_flashcard.get_flashcard(db_session, card.id).word == "apple"

        updated = crud_flashcard.update_flashcard(
            db_session,
            card,
            CardUpdate(translation="kirmizi elma"),
        )
        assert updated.word == "apple"
        assert updated.translation == "kirmizi elma"

        crud_flashcard.delete_flashcard(db_session, updated)
        assert crud_flashcard.get_flashcard(db_session, card.id) is None

    def test_get_public_flashcards_pagination(self, db_session, test_user, other_user):
        crud_flashcard.create_flashcard(
            db_session, CardBase(word="priv", translation="ozel", is_public=False), test_user.id
        )
        c1 = crud_flashcard.create_flashcard(
            db_session, CardBase(word="pub1", translation="acik1", is_public=True), test_user.id
        )
        c2 = crud_flashcard.create_flashcard(
            db_session, CardBase(word="pub2", translation="acik2", is_public=True), other_user.id
        )

        cards, total = crud_flashcard.get_public_flashcards(db_session, skip=0, limit=1)
        assert total == 2
        assert len(cards) == 1
        assert cards[0].id == c2.id  # ordered by id desc

        cards_page2, total2 = crud_flashcard.get_public_flashcards(db_session, skip=1, limit=1)
        assert total2 == 2
        assert cards_page2[0].id == c1.id

    def test_get_user_flashcards_search_and_prefix_boost(self, db_session, test_user, other_user):
        crud_flashcard.create_flashcard(
            db_session, CardBase(word="pineapple", translation="ananas"), test_user.id
        )
        crud_flashcard.create_flashcard(
            db_session, CardBase(word="fruit", translation="apple pie"), test_user.id
        )
        crud_flashcard.create_flashcard(
            db_session, CardBase(word="apple", translation="elma"), test_user.id
        )
        crud_flashcard.create_flashcard(
            db_session, CardBase(word="apple", translation="other user"), other_user.id
        )

        cards, total = crud_flashcard.get_user_flashcards(db_session, test_user.id, q="apple")
        assert total == 3
        # Prefix match on word ("apple") comes first, then prefix on translation ("apple pie"), then contains ("pineapple")
        assert [c.word for c in cards] == ["apple", "fruit", "pineapple"]

    def test_get_user_flashcards_escapes_like_wildcards(self, db_session, test_user):
        crud_flashcard.create_flashcard(
            db_session, CardBase(word="50% off", translation="indirim"), test_user.id
        )
        crud_flashcard.create_flashcard(
            db_session, CardBase(word="500 days", translation="gun"), test_user.id
        )

        cards, total = crud_flashcard.get_user_flashcards(db_session, test_user.id, q="50%")
        assert total == 1
        assert cards[0].word == "50% off"


class TestCrudProgress:
    def test_create_and_update_progress(self, db_session, test_user):
        card = crud_flashcard.create_flashcard(
            db_session, CardBase(word="book", translation="kitap"), test_user.id
        )
        now = datetime.now(timezone.utc)
        created = crud_progress.create_or_update_progress(
            db_session,
            test_user.id,
            card.id,
            ProgressBase(
                iterations=1,
                interval=1,
                ease_factor=2.5,
                status="learning",
                next_review_date=now + timedelta(days=1),
                last_reviewed_at=now,
            ),
        )
        assert created.iterations == 1

        updated = crud_progress.create_or_update_progress(
            db_session,
            test_user.id,
            card.id,
            ProgressBase(
                iterations=2,
                interval=3,
                ease_factor=2.6,
                status="learning",
                next_review_date=now + timedelta(days=3),
                last_reviewed_at=now,
            ),
        )
        assert updated.id == created.id
        assert updated.iterations == 2
        assert updated.interval == 3

    def test_get_due_flashcards_includes_unstudied_and_sorts_overdue_first(self, db_session, test_user):
        now = datetime.now(timezone.utc)
        unstudied = crud_flashcard.create_flashcard(
            db_session, CardBase(word="new_card", translation="yeni"), test_user.id
        )
        overdue = crud_flashcard.create_flashcard(
            db_session, CardBase(word="overdue_card", translation="gecikmis"), test_user.id
        )
        future = crud_flashcard.create_flashcard(
            db_session, CardBase(word="future_card", translation="gelecek"), test_user.id
        )
        mastered = crud_flashcard.create_flashcard(
            db_session, CardBase(word="mastered_card", translation="ogrenildi"), test_user.id
        )

        crud_progress.create_or_update_progress(
            db_session,
            test_user.id,
            overdue.id,
            ProgressBase(
                iterations=1,
                interval=1,
                ease_factor=2.5,
                status="learning",
                next_review_date=now - timedelta(days=2),
            ),
        )
        crud_progress.create_or_update_progress(
            db_session,
            test_user.id,
            future.id,
            ProgressBase(
                iterations=2,
                interval=5,
                ease_factor=2.5,
                status="learning",
                next_review_date=now + timedelta(days=5),
            ),
        )
        crud_progress.create_or_update_progress(
            db_session,
            test_user.id,
            mastered.id,
            ProgressBase(
                iterations=6,
                interval=50,
                ease_factor=2.6,
                status="mastered",
                next_review_date=now - timedelta(days=1),
            ),
        )

        due_cards = crud_progress.get_due_flashcards_for_user(db_session, test_user.id)
        due_ids = [c.id for c in due_cards]
        assert due_ids == [overdue.id, unstudied.id]

    def test_get_users_with_due_cards(self, db_session, test_user, other_user):
        now = datetime.now(timezone.utc)
        no_email_user = crud_user.create_user(
            db_session,
            UserCreate(username="noemail", password="Password123", email=None),
        )

        # test_user: 1 unstudied + 1 due learning + 1 mastered (ignored) => due_count == 2
        crud_flashcard.create_flashcard(
            db_session, CardBase(word="w1", translation="t1"), test_user.id
        )
        due_card = crud_flashcard.create_flashcard(
            db_session, CardBase(word="w2", translation="t2"), test_user.id
        )
        mastered_card = crud_flashcard.create_flashcard(
            db_session, CardBase(word="w3", translation="t3"), test_user.id
        )
        crud_progress.create_or_update_progress(
            db_session,
            test_user.id,
            due_card.id,
            ProgressBase(
                iterations=1,
                interval=1,
                ease_factor=2.5,
                status="learning",
                next_review_date=now - timedelta(hours=1),
            ),
        )
        crud_progress.create_or_update_progress(
            db_session,
            test_user.id,
            mastered_card.id,
            ProgressBase(
                iterations=5,
                interval=45,
                ease_factor=2.6,
                status="mastered",
                next_review_date=now - timedelta(days=1),
            ),
        )

        # other_user: only a future card => should NOT appear
        future_card = crud_flashcard.create_flashcard(
            db_session, CardBase(word="w4", translation="t4"), other_user.id
        )
        crud_progress.create_or_update_progress(
            db_session,
            other_user.id,
            future_card.id,
            ProgressBase(
                iterations=1,
                interval=3,
                ease_factor=2.5,
                status="learning",
                next_review_date=now + timedelta(days=3),
            ),
        )

        # no_email_user: has unstudied card but no email => should NOT appear
        crud_flashcard.create_flashcard(
            db_session, CardBase(word="w5", translation="t5"), no_email_user.id
        )

        recipients = crud_progress.get_users_with_due_cards(db_session)
        assert recipients == [
            {
                "user_id": test_user.id,
                "username": test_user.username,
                "email": test_user.email,
                "due_count": 2,
            }
        ]
