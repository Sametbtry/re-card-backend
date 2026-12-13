import pytest
from pydantic import ValidationError

from schemas.auth_schema import UserCreate, password_strength, space_control
from schemas.users_schema import UserEmailUpdate
from schemas.validators import (
    EMAIL_ERROR_MESSAGE,
    is_valid_email,
    validate_and_normalize_email,
)


class TestEmailValidation:
    @pytest.mark.parametrize(
        "email",
        [
            "user@example.com",
            "first.last+tag@sub.domain.org",
            "user_123@test-site.co",
            "a@b.tr",
        ],
    )
    def test_valid_emails(self, email):
        assert is_valid_email(email) is True

    @pytest.mark.parametrize(
        "email",
        [
            "",
            "plainaddress",
            "user@",
            "@example.com",
            "user@localhost",
            "user@domain.c",
            "user@domain.123",
            "user name@example.com",
            "Name <user@example.com>",
            ".user@example.com",
            "user.@example.com",
            "us..er@example.com",
            "user@-example.com",
            "user@example-.com",
            "user@@example.com",
            ("a" * 65) + "@example.com",
            "a@" + ("b" * 250) + ".com",
        ],
    )
    def test_invalid_emails(self, email):
        assert is_valid_email(email) is False

    def test_validate_and_normalize_email_none_and_blank(self):
        assert validate_and_normalize_email(None) is None
        assert validate_and_normalize_email("") is None
        assert validate_and_normalize_email("   \t\n  ") is None

    def test_validate_and_normalize_email_trims_and_lowercases(self):
        assert validate_and_normalize_email("  Alice.Smith@Example.COM ") == "alice.smith@example.com"

    def test_validate_and_normalize_email_raises_on_invalid(self):
        with pytest.raises(ValueError, match="Geçerli bir e-posta adresi giriniz"):
            validate_and_normalize_email("not-an-email")
        assert "email@example.com" in EMAIL_ERROR_MESSAGE


class TestAuthAndUserSchemas:
    def test_space_control(self):
        assert space_control("valid_user") == "valid_user"
        with pytest.raises(ValueError, match="boşluk içeremez"):
            space_control("bad user")

    def test_password_strength(self):
        assert password_strength("Abcdef12") == "Abcdef12"
        with pytest.raises(ValueError):
            password_strength("Abc1234")  # too short (<8)
        with pytest.raises(ValueError):
            password_strength("abcdefgh")  # no digit
        with pytest.raises(ValueError):
            password_strength("12345678")  # no letter

    def test_user_create_normalizes_email(self):
        user = UserCreate(
            username="alice",
            password="Password1",
            email="  ALICE@Example.COM  ",
        )
        assert user.email == "alice@example.com"

    def test_user_create_blank_email_becomes_none(self):
        user = UserCreate(username="alice", password="Password1", email="   ")
        assert user.email is None

    def test_user_create_rejects_spaces_and_weak_password(self):
        with pytest.raises(ValidationError):
            UserCreate(username="alice bob", password="Password1")
        with pytest.raises(ValidationError):
            UserCreate(username="alice", password="Password 1")
        with pytest.raises(ValidationError):
            UserCreate(username="alice", password="weak")

    def test_user_email_update_schema(self):
        assert UserEmailUpdate(email="  NEW@Example.com ").email == "new@example.com"
        assert UserEmailUpdate(email="  ").email is None
        assert UserEmailUpdate(email=None).email is None
        with pytest.raises(ValidationError):
            UserEmailUpdate(email="invalid-email")
