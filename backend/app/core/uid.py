import secrets
import string

_ALPHABET = string.ascii_letters + string.digits


def generate_uid(length: int = 16) -> str:
    """Generate a URL-safe random UID similar to the old PHP `_uid` values."""
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))
