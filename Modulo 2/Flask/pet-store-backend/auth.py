from functools import wraps

from flask import current_app, g, request

from errors import ForbiddenError, UnauthorizedError
from jwt_manager import ACCESS_TOKEN
from managers.user_manager import user_manager
from models import ROLE_ADMIN


def get_jwt_manager():
    return current_app.extensions["jwt_manager"]


def get_bearer_token():
    authorization = request.headers.get("Authorization", "")

    if not authorization.startswith("Bearer "):
        raise UnauthorizedError("Authentication required")

    token = authorization.removeprefix("Bearer ").strip()

    if not token:
        raise UnauthorizedError("Authentication required")

    return token


def require_auth(role=None):
    """Checks the access token and, optionally, the user's role.

    The user is loaded from the database on every request, so a role
    change or a deleted account takes effect immediately.
    """

    def decorator(view_function):
        @wraps(view_function)
        def wrapped(*args, **kwargs):
            token = get_bearer_token()
            decoded = get_jwt_manager().decode(token, ACCESS_TOKEN)

            if decoded is None:
                raise UnauthorizedError("Invalid or expired access token")

            user = user_manager.get_by_id(int(decoded["sub"]))

            if user is None:
                raise UnauthorizedError("The user of this token no longer exists")

            if role is not None and user["role"] != role:
                raise ForbiddenError("Only administrators can do this")

            g.current_user = user
            return view_function(*args, **kwargs)

        return wrapped

    return decorator


def require_admin():
    return require_auth(role=ROLE_ADMIN)


def current_user():
    return g.current_user


def is_admin():
    return g.current_user["role"] == ROLE_ADMIN
