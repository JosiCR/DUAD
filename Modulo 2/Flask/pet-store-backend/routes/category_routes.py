from flask import Blueprint, jsonify

from auth import require_admin, require_auth
from managers.category_manager import category_manager
from validators import get_json_body, parse_text, reject_unknown_fields, require_fields

category_blueprint = Blueprint("categories", __name__, url_prefix="/categories")


def parse_category_name():
    data = get_json_body()
    reject_unknown_fields(data, {"name"})
    require_fields(data, ["name"])
    return parse_text(data["name"], "name", 50)


@category_blueprint.route("", methods=["GET"])
@require_auth()
def get_categories():
    return jsonify(categories=category_manager.get_all()), 200


@category_blueprint.route("/<int:category_id>", methods=["GET"])
@require_auth()
def get_category(category_id):
    return jsonify(category_manager.get_by_id(category_id)), 200


@category_blueprint.route("", methods=["POST"])
@require_admin()
def create_category():
    return jsonify(category_manager.create(parse_category_name())), 201


@category_blueprint.route("/<int:category_id>", methods=["PUT"])
@require_admin()
def update_category(category_id):
    return jsonify(category_manager.update(category_id, parse_category_name())), 200


@category_blueprint.route("/<int:category_id>", methods=["DELETE"])
@require_admin()
def delete_category(category_id):
    category_manager.delete(category_id)
    return jsonify(message="Category deleted successfully"), 200
