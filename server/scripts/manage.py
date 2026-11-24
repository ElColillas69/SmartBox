"""Admin CLI. There is no public sign-up page; accounts and devices are created here.

    python -m scripts.manage create-user adrian
    python -m scripts.manage add-device drybox-01 "Kitchen dry box" adrian
"""
import getpass
import sys

from app.auth import hash_password
from app.db import Device, SessionLocal, User, init_db


def main():
    init_db()
    if len(sys.argv) >= 3 and sys.argv[1] == "create-user":
        username = sys.argv[2]
        pw = getpass.getpass("Password (min 10 chars): ")
        if len(pw) < 10 or pw != getpass.getpass("Again: "):
            sys.exit("Passwords must match and be at least 10 characters")
        with SessionLocal() as db:
            db.add(User(username=username, password_hash=hash_password(pw)))
            db.commit()
        print("Created user", username)
    elif len(sys.argv) == 5 and sys.argv[1] == "add-device":
        _, _, device_id, name, owner = sys.argv
        with SessionLocal() as db:
            user = db.query(User).filter_by(username=owner).first()
            if not user:
                sys.exit("No such user")
            db.add(Device(id=device_id, name=name, owner_id=user.id))
            db.commit()
        print("Registered", device_id, "for", owner)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()