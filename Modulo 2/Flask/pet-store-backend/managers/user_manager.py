from sqlalchemy import func, select
from werkzeug.security import check_password_hash, generate_password_hash

from cache_manager import ALL_INVOICES_KEY, get_cache, invoice_key, user_invoices_key
from database import SessionLocal
from errors import BadRequestError, ConflictError, NotFoundError
from models import ROLE_ADMIN, ROLE_CLIENT, Invoice, Role, User

VALID_ROLES = (ROLE_ADMIN, ROLE_CLIENT)


class UserManager:
    def create(self, name, email, password, role=ROLE_CLIENT):
        with SessionLocal() as session:
            if self._email_exists(session, email):
                raise ConflictError("A user with that email already exists")

            user = User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
                role=self._get_role(session, role),
            )
            session.add(user)
            session.commit()

            return self.serialize(user)

    def get_all(self):
        with SessionLocal() as session:
            users = session.scalars(select(User).order_by(User.id)).all()
            return [self.serialize(user) for user in users]

    def get_by_id(self, user_id):
        with SessionLocal() as session:
            user = session.get(User, user_id)
            return self.serialize(user) if user else None

    def get_by_credentials(self, email, password):
        with SessionLocal() as session:
            user = session.scalar(select(User).where(User.email == email))

            if user is None or not check_password_hash(user.password_hash, password):
                return None

            return self.serialize(user)

    def update(self, user_id, data, current_user_id):
        with SessionLocal() as session:
            user = session.get(User, user_id)

            if user is None:
                raise NotFoundError("User not found")

            # Same rule as delete(): if an admin could demote themselves, the
            # last admin could leave the app with nobody able to manage it.
            if (
                user_id == current_user_id
                and data.get("role") in VALID_ROLES
                and data["role"] != user.role.name
            ):
                raise ConflictError("You cannot change your own role")

            if "email" in data and data["email"] != user.email:
                if self._email_exists(session, data["email"]):
                    raise ConflictError("A user with that email already exists")
                user.email = data["email"]

            if "name" in data:
                user.name = data["name"]

            if "password" in data:
                user.password_hash = generate_password_hash(data["password"])

            if "role" in data:
                user.role = self._get_role(session, data["role"])

            session.commit()
            result = self.serialize(user)

            if "name" in data or "email" in data:
                # Invoices show the buyer's name and email.
                self._invalidate_user_invoices(session, user_id)

            return result

    def delete(self, user_id, current_user_id):
        if user_id == current_user_id:
            raise ConflictError("You cannot delete your own account")

        with SessionLocal() as session:
            user = session.get(User, user_id)

            if user is None:
                raise NotFoundError("User not found")

            invoice_count = session.scalar(
                select(func.count(Invoice.id)).where(Invoice.user_id == user_id)
            )

            if invoice_count:
                raise ConflictError(
                    "This user has invoices and cannot be deleted"
                )

            session.delete(user)
            session.commit()

    def get_roles(self):
        with SessionLocal() as session:
            roles = session.scalars(select(Role).order_by(Role.id)).all()
            return [{"id": role.id, "name": role.name} for role in roles]

    @staticmethod
    def _invalidate_user_invoices(session, user_id):
        invoice_numbers = session.scalars(
            select(Invoice.invoice_number).where(Invoice.user_id == user_id)
        ).all()

        if invoice_numbers:
            get_cache().delete_data(
                ALL_INVOICES_KEY,
                user_invoices_key(user_id),
                *[invoice_key(number) for number in invoice_numbers],
            )

    @staticmethod
    def _email_exists(session, email):
        return session.scalar(select(User.id).where(User.email == email)) is not None

    @staticmethod
    def _get_role(session, role_name):
        if role_name not in VALID_ROLES:
            raise BadRequestError(f"role must be one of: {', '.join(VALID_ROLES)}")

        role = session.scalar(select(Role).where(Role.name == role_name))

        if role is None:
            # Roles are created by scripts/init_db.py (or the test setup).
            role = Role(name=role_name)
            session.add(role)

        return role

    @staticmethod
    def serialize(user):
        return {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role.name,
            "created_at": user.created_at.isoformat(),
        }


user_manager = UserManager()
