from flask import Blueprint, jsonify, request

from auth import require_admin, require_auth
from errors import BadRequestError
from managers.product_manager import product_manager
from validators import (
    get_json_body,
    parse_non_negative_int,
    parse_positive_int,
    parse_price,
    parse_query_int,
    parse_text,
    reject_unknown_fields,
    require_fields,
)

product_blueprint = Blueprint("products", __name__, url_prefix="/products")

PRODUCT_FIELDS = {"name", "description", "price", "stock", "image_url", "category_id"}
REQUIRED_PRODUCT_FIELDS = ["name", "price", "stock", "category_id"]


def parse_product_data(data, partial):
    reject_unknown_fields(data, PRODUCT_FIELDS)

    if not partial:
        require_fields(data, REQUIRED_PRODUCT_FIELDS)
    elif not data:
        raise BadRequestError("Send at least one field to update")

    parsed = {}

    if "name" in data:
        parsed["name"] = parse_text(data["name"], "name", 100)
    if "description" in data:
        parsed["description"] = parse_text(
            data["description"], "description", 2000, required=False
        )
    if "price" in data:
        parsed["price"] = parse_price(data["price"])
    if "stock" in data:
        parsed["stock"] = parse_non_negative_int(data["stock"], "stock")
    if "image_url" in data:
        parsed["image_url"] = parse_text(
            data["image_url"], "image_url", 255, required=False
        )
    if "category_id" in data:
        parsed["category_id"] = parse_positive_int(data["category_id"], "category_id")

    return parsed


@product_blueprint.route("", methods=["GET"])
@require_auth()
def get_products():
    products = product_manager.get_all(
        category_id=parse_query_int("category_id"),
        search=request.args.get("search", "").strip(),
    )
    return jsonify(products=products), 200


@product_blueprint.route("/<int:product_id>", methods=["GET"])
@require_auth()
def get_product(product_id):
    return jsonify(product_manager.get_by_id(product_id)), 200


@product_blueprint.route("", methods=["POST"])
@require_admin()
def create_product():
    data = parse_product_data(get_json_body(), partial=False)
    return jsonify(product_manager.create(data)), 201


@product_blueprint.route("/<int:product_id>", methods=["PUT"])
@require_admin()
def update_product(product_id):
    data = parse_product_data(get_json_body(), partial=True)
    return jsonify(product_manager.update(product_id, data)), 200


@product_blueprint.route("/<int:product_id>", methods=["DELETE"])
@require_admin()
def delete_product(product_id):
    product_manager.delete(product_id)
    return jsonify(message="Product deleted successfully"), 200
