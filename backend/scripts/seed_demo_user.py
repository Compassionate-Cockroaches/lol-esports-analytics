"""Seed a read-only demo account.

Creates (or resets) a user with the `public` role so a public deployment can be
browsed without handing anyone write access. Reads are public in the API;
this account exists because the frontend requires a session to render pages.

Usage, with the backend's .env in place:

    python scripts/seed_demo_user.py
    python scripts/seed_demo_user.py --username demo --password "some other password"

Never give this account the admin or analyst role.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlmodel import Session, select  # noqa: E402

from app.core.database import engine  # noqa: E402
from app.core.security import get_password_hash  # noqa: E402
from app.models.user import User  # noqa: E402


def seed(username: str, password: str, email: str) -> None:
    with Session(engine) as session:
        existing = session.exec(select(User).where(User.username == username)).first()

        if existing:
            if existing.role != "public":
                raise SystemExit(
                    f"Refusing to touch '{username}': it has role '{existing.role}', "
                    "not 'public'. Pick another username for the demo account."
                )
            existing.hashed_password = get_password_hash(password)
            existing.disabled = False
            session.add(existing)
            session.commit()
            print(f"Reset password for existing demo account '{username}'.")
            return

        session.add(
            User(
                username=username,
                email=email,
                full_name="Read-only demo",
                hashed_password=get_password_hash(password),
                role="public",
                disabled=False,
            )
        )
        session.commit()
        print(f"Created read-only demo account '{username}'.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", default="demo")
    parser.add_argument("--password", default="demo-read-only")
    parser.add_argument("--email", default="demo@example.com")
    args = parser.parse_args()

    seed(args.username, args.password, args.email)
