from flask import Blueprint, jsonify

from auth import current_user, is_admin, require_admin, require_auth
from errors import BadRequestError, NotFoundError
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

user_blueprint = Blueprint("users", __name__)

USER_FIELDS = {"name", "email", "password", "role"}


def parse_user_data(data, partial):
    reject_unknown_fields(data, USER_FIELDS)

    if not partial:
        require_fields(data, ["name", "email", "password"])
    elif not data:
        raise BadRequestError("Send at least one field to update")

    parsed = {}

    if "name" in data:
        parsed["name"] = parse_text(data["name"], "name", 100)
    if "email" in data:
        parsed["email"] = parse_email(data["email"])
    if "password" in data:
        parsed["password"] = parse_password(data["password"])
    if "role" in data:
        if not isinstance(data["role"], str):
            raise BadRequestError("role must be text")
        parsed["role"] = data["role"]

    return parsed


@user_blueprint.route("/users", methods=["GET"])
@require_admin()
def get_users():
    return jsonify(users=user_manager.get_all()), 200


@user_blueprint.route("/users/<int:user_id>", methods=["GET"])
@require_auth()
def get_user(user_id):
    # Clients can only see their own profile.
    if not is_admin() and user_id != current_user()["id"]:
        raise NotFoundError("User not found")

    user = user_manager.get_by_id(user_id)

    if user is None:
        raise NotFoundError("User not found")

    return jsonify(user), 200


@user_blueprint.route("/users", methods=["POST"])
@require_admin()
def create_user():
    data = parse_user_data(get_json_body(), partial=False)
    user = user_manager.create(role=data.pop("role", ROLE_CLIENT), **data)
    return jsonify(user), 201


@user_blueprint.route("/users/<int:user_id>", methods=["PUT"])
@require_admin()
def update_user(user_id):
    data = parse_user_data(get_json_body(), partial=True)
    return jsonify(user_manager.update(user_id, data, current_user()["id"])), 200


@user_blueprint.route("/users/<int:user_id>", methods=["DELETE"])
@require_admin()
def delete_user(user_id):
    user_manager.delete(user_id, current_user()["id"])
    return jsonify(message="User deleted successfully"), 200


@user_blueprint.route("/roles", methods=["GET"])
@require_admin()
def get_roles():
    return jsonify(roles=user_manager.get_roles()), 200
