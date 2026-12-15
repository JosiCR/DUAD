from flask import Blueprint, jsonify

from auth import current_user, get_jwt_manager, require_auth
from errors import BadRequestError, UnauthorizedError
from jwt_manager import REFRESH_TOKEN
from managers.user_manager import user_manager
from models import ROLE_CLIENT
from validators import (
    get_json_body,
    parse_email,
    parse_password,
    parse_text,
    reject_unknown_fields,
    require_fields,
)

auth_blueprint = Blueprint("auth", __name__, url_prefix="/auth")


@auth_blueprint.route("/register", methods=["POST"])
def register():
    data = get_json_body()
    reject_unknown_fields(data, {"name", "email", "password"})
    require_fields(data, ["name", "email", "password"])

    # Public registration always creates clients. Only an admin can
    # create other admins (POST /users).
    user = user_manager.create(
        name=parse_text(data["name"], "name", 100),
        email=parse_email(data["email"]),
        password=parse_password(data["password"]),
        role=ROLE_CLIENT,
    )
    tokens = get_jwt_manager().generate_tokens(user)

    return jsonify(user=user, **tokens), 201


@auth_blueprint.route("/login", methods=["POST"])
def login():
    data = get_json_body()
    require_fields(data, ["email", "password"])

    if not isinstance(data["email"], str) or not isinstance(data["password"], str):
        raise BadRequestError("email and password must be text")

    user = user_manager.get_by_credentials(
        data["email"].strip().lower(), data["password"]
    )

    if user is None:
        raise UnauthorizedError("Invalid email or password")

    tokens = get_jwt_manager().generate_tokens(user)
    return jsonify(user=user, **tokens), 200


@auth_blueprint.route("/refresh", methods=["POST"])
def refresh():
    data = get_json_body()
    require_fields(data, ["refresh_token"])

    refresh_token = data["refresh_token"]

    if not isinstance(refresh_token, str) or not refresh_token:
        raise BadRequestError("refresh_token must be text")

    decoded = get_jwt_manager().decode(refresh_token, REFRESH_TOKEN)

    if decoded is None:
        raise UnauthorizedError("Invalid or expired refresh token")

    user = user_manager.get_by_id(int(decoded["sub"]))

    if user is None:
        raise UnauthorizedError("The user of this token no longer exists")

    tokens = get_jwt_manager().generate_tokens(user)
    return jsonify(**tokens), 200


@auth_blueprint.route("/me", methods=["GET"])
@require_auth()
def me():
    return jsonify(current_user()), 200
