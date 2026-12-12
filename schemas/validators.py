import re

EMAIL_ERROR_MESSAGE = "Geçerli bir e-posta adresi giriniz (örnek: email@example.com)"

_LOCAL_PART_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+$")
_DOMAIN_LABEL_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_TLD_RE = re.compile(r"^[A-Za-z]{2,}$")


def is_valid_email(value: str) -> bool:
    """
    Validates strict `email@example.com` format compatible with Resend's `to` field.
    Rejects display-name syntax like `Name <email@example.com>`, whitespace, and invalid domains.
    """
    if not value or len(value) > 254:
        return False

    if any(ch.isspace() for ch in value) or "<" in value or ">" in value:
        return False

    parts = value.split("@")
    if len(parts) != 2:
        return False

    local, domain = parts
    if not local or len(local) > 64 or not domain or len(domain) > 253:
        return False

    if local.startswith(".") or local.endswith(".") or ".." in local:
        return False

    if not _LOCAL_PART_RE.match(local):
        return False

    labels = domain.split(".")
    if len(labels) < 2:
        return False

    if not all(_DOMAIN_LABEL_RE.match(label) for label in labels):
        return False

    if not _TLD_RE.match(labels[-1]):
        return False

    return True


def validate_and_normalize_email(value: str | None) -> str | None:
    """
    Trims and lowercases an optional email address.
    Empty or whitespace-only strings are normalized to None so NULL is stored in DB.
    Raises ValueError if non-empty and not in valid `email@example.com` format.
    """
    if value is None:
        return None

    cleaned = value.strip().lower()
    if not cleaned:
        return None

    if not is_valid_email(cleaned):
        raise ValueError(EMAIL_ERROR_MESSAGE)

    return cleaned
