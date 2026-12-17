"""Creates an administrator account:  python create_admin.py"""

from getpass import getpass

from config import Config
from database import configure_database
from errors import ApiError
from managers.user_manager import user_manager
from models import ROLE_ADMIN
from validators import parse_email, parse_password, parse_text


def main():
    configure_database(Config.DATABASE_URL)

    name = input("Admin name: ")
    email = input("Admin email: ")
    password = getpass("Admin password (min 8 characters, hidden): ")

    try:
        admin = user_manager.create(
            name=parse_text(name, "name", 100),
            email=parse_email(email),
            password=parse_password(password),
            role=ROLE_ADMIN,
        )
    except ApiError as error:
        print(f"Could not create the admin: {error.message}")
        return

    print(f"Admin created successfully: {admin['email']}")


if __name__ == "__main__":
    main()
