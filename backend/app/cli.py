"""Operator commands. Run inside the API container:

docker compose exec api python -m app.cli create-admin you@example.com
"""

import getpass
import sys
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.core.security import hash_password
from app.models import RoleCode, User
from app.schemas.accounts import PRIVACY_VERSION


def create_admin(email: str) -> None:
    """Platform administrators can't register through the website, on purpose."""
    typed = sys.stdin.isatty()
    password = getpass.getpass("Password (10+ characters): ") if typed else sys.stdin.readline()
    password = password.rstrip("\r\n")
    if len(password) < 10:
        sys.exit("The password must have at least 10 characters.")
    with Session(get_engine()) as db:
        db.add(
            User(
                role=RoleCode.PLATFORM_ADMIN,
                email=email,
                password_hash=hash_password(password),
                privacy_version=PRIVACY_VERSION,
                privacy_accepted_at=datetime.now(UTC),
            )
        )
        db.commit()
    print(f"Created platform administrator {email}.")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "create-admin":
        sys.exit(__doc__)
    create_admin(sys.argv[2])
