from __future__ import annotations

import base64
import io
import secrets
from typing import Iterable

try:
    import pyotp
except ImportError:  # pragma: no cover
    pyotp = None  # type: ignore

try:
    import qrcode
except ImportError:  # pragma: no cover
    qrcode = None  # type: ignore


def generate_secret() -> str:
    if pyotp is None:
        return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")
    return pyotp.random_base32()


def provisioning_uri(secret: str, *, account: str, issuer: str = "IonoraConnect") -> str:
    if pyotp is None:
        return f"otpauth://totp/{issuer}:{account}?secret={secret}&issuer={issuer}"
    return pyotp.TOTP(secret).provisioning_uri(name=account, issuer_name=issuer)


def verify_code(secret: str, code: str) -> bool:
    if not secret or not code:
        return False
    if pyotp is None:
        return False
    try:
        return pyotp.TOTP(secret).verify(code, valid_window=1)
    except Exception:
        return False


def generate_recovery_codes(count: int = 8) -> list[str]:
    return [f"{secrets.token_hex(2)}-{secrets.token_hex(2)}-{secrets.token_hex(2)}" for _ in range(count)]


def code_in(codes: Iterable[str], code: str) -> bool:
    code_lc = code.strip().lower()
    return any(c.lower() == code_lc for c in codes)


def consume_recovery_code(codes: list[str], code: str) -> list[str]:
    code_lc = code.strip().lower()
    return [c for c in codes if c.lower() != code_lc]


def qr_png_data_url(otpauth_uri: str) -> str:
    """Return a data: URL containing a PNG of the QR. Returns empty string if `qrcode` missing."""
    if qrcode is None:
        return ""
    img = qrcode.make(otpauth_uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
