"""Small admin tool. Run from the backend folder:

    python -m app.manage list
    python -m app.manage promote <username>     (give the admin role)
    python -m app.manage demote <username>
"""
import argparse
import sys

from sqlalchemy import select

from .database import Base, SessionLocal, engine
from .models import User


def main() -> None:
    parser = argparse.ArgumentParser(description="BEESocial admin tool")
    parser.add_argument("command", choices=["list", "promote", "demote"])
    parser.add_argument("username", nargs="?")
    args = parser.parse_args()

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if args.command == "list":
            for u in db.scalars(select(User).order_by(User.id)):
                print(f"{u.id:>3}  {u.username:<16} {u.role}")
            return
        if not args.username:
            sys.exit("Please give a username.")
        user = db.scalar(select(User).where(User.username == args.username.lower()))
        if user is None:
            sys.exit(f"No user named {args.username}.")
        user.role = "admin" if args.command == "promote" else "user"
        db.commit()
        print(f"{user.username} is now '{user.role}'.")


if __name__ == "__main__":
    main()
