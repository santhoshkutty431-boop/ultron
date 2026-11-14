"""
Set or reset the ULTRON Owner credentials in the SQLite database.
Usage:
    python scripts/set_owner_password.py <username> <new_password>
    python scripts/set_owner_password.py admin mynewpassword
"""

import sys
import uuid
from backend.app.db.session import SessionLocal
from backend.app.db.models import User
from backend.app.core.security import hash_password

def set_owner(username: str, password: str):
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == username.strip()).first()
        if user:
            user.hashed_password = hash_password(password)
            user.role = "OWNER"
            user.is_active = True
            print(f"[OK] Successfully updated password for Owner: {username}")
        else:
            new_user = User(
                id=str(uuid.uuid4()),
                username=username.strip(),
                hashed_password=hash_password(password),
                role="OWNER",
                is_active=True
            )
            db.add(new_user)
            print(f"[OK] Successfully created new Owner: {username}")
        db.commit()
    finally:
        db.close()

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python scripts/set_owner_password.py <username> <password>")
        sys.exit(1)
    set_owner(sys.argv[1], sys.argv[2])
