"""Makes an existing account a Super Admin. Run it in the backend folder:

python -m app.make_super_admin person@example.com
"""

import sys

from app.core.database import SessionLocal
from app.core.errors import AppError
from app.services.accounts import find_user
from app.services.admin import make_super_admin


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("Write one email address after the command.")
    with SessionLocal() as db:
        user = find_user(db, sys.argv[1].strip().lower())
        if user is None:
            sys.exit("No account has this email.")
        try:
            make_super_admin(db, user)
        except AppError as error:
            sys.exit(error.message)
    print(f"{user.email} is now a Super Admin.")


if __name__ == "__main__":
    main()
