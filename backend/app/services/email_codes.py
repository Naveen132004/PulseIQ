"""One-time codes sent by email, to confirm an address and to reset a password.

The two `send_` functions run after the response has gone, so neither the answer nor the time it
takes shows whether an address has an account.
"""

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_engine
from app.core.errors import AppError
from app.core.security import hash_password
from app.integrations import mail
from app.models import EmailCode, User
from app.services import accounts, audit

Kind = Literal["reset", "verify"]
LIFETIME = timedelta(minutes=10)
MAX_TRIES = 5
BAD_CODE = AppError(
    400, "bad_code", "That code is wrong or has expired. Check it or ask for a new one."
)


def _hash(user_id: uuid.UUID, kind: Kind, code: str) -> str:
    """Keyed, because a plain hash of six digits could be reversed by trying them all."""
    key = get_settings().jwt_secret.get_secret_value().encode()
    return hmac.new(key, f"email-code:{user_id}:{kind}:{code}".encode(), hashlib.sha256).hexdigest()


def _new_code(db: Session, user: User, kind: Kind) -> str:
    """Only the newest code of each kind works."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.execute(delete(EmailCode).where(EmailCode.user_id == user.id, EmailCode.kind == kind))
    db.add(
        EmailCode(
            user_id=user.id,
            kind=kind,
            code_hash=_hash(user.id, kind, code),
            tries=0,
            expires_at=datetime.now(UTC) + LIFETIME,
        )
    )
    db.commit()
    return code


def send_reset(email: str) -> None:
    with Session(get_engine()) as db:
        user = db.scalar(select(User).where(User.email == email, User.is_active))
        if user is None:
            return
        audit.record(db, "password.reset_requested", user.id)
        code = _new_code(db, user, "reset")
        mail.send(
            user.email,
            "Your PulseIQ password reset code",
            f"{code} is your code to choose a new PulseIQ password.\n\n"
            "It works once, for 10 minutes. Never share it with anyone. If this wasn't you, "
            "ignore this email and your password stays the same.",
            code,
        )


def send_verification(email: str) -> None:
    with Session(get_engine()) as db:
        user = db.scalar(select(User).where(User.email == email, User.is_active))
        if user is None or user.email_verified:
            return
        code = _new_code(db, user, "verify")
        mail.send(
            user.email,
            "Your PulseIQ confirmation code",
            f"{code} is your code to confirm this email address for PulseIQ.\n\n"
            "It works once, for 10 minutes. Never share it with anyone. If you didn't create a "
            "PulseIQ account, ignore this email.",
            code,
        )


def _use(db: Session, user: User | None, kind: Kind, code: str) -> User:
    """Each try is counted before the code is compared, so tries sent together all count."""
    if user is None or not user.is_active:
        raise BAD_CODE
    stored = db.scalar(
        update(EmailCode)
        .where(
            EmailCode.user_id == user.id,
            EmailCode.kind == kind,
            EmailCode.expires_at > datetime.now(UTC),
            EmailCode.tries < MAX_TRIES,
        )
        .values(tries=EmailCode.tries + 1)
        .returning(EmailCode.code_hash)
    )
    if stored is None or not hmac.compare_digest(stored, _hash(user.id, kind, code)):
        db.commit()  # keep the count
        raise BAD_CODE
    db.execute(delete(EmailCode).where(EmailCode.user_id == user.id, EmailCode.kind == kind))
    return user


def _confirm(user: User) -> None:
    user.email_verified_at = user.email_verified_at or datetime.now(UTC)
    user.signup_pending = False


def reset_password(db: Session, email: str, code: str, password: str) -> str:
    """Logs the account out everywhere and returns its address, so its owner can be told."""
    user = _use(db, db.scalar(select(User).where(User.email == email)), "reset", code)
    user.password_hash = hash_password(password)
    # The code arrived at the address, which is all that confirming it would show.
    _confirm(user)
    db.execute(delete(EmailCode).where(EmailCode.user_id == user.id))
    accounts.end_session(db, user.id, action="password.reset")
    return user.email


def send_password_changed(email: str) -> None:
    mail.send(
        email,
        "Your PulseIQ password was changed",
        "The password of your PulseIQ account was just changed, and every device was logged out."
        '\n\nIf this wasn\'t you, choose "Forgot your password?" on the login page now.',
    )


def verify_email(db: Session, user: User, code: str) -> None:
    if user.email_verified:
        return
    _confirm(_use(db, user, "verify", code))
    audit.record(db, "email.verified", user.id)
    db.commit()
