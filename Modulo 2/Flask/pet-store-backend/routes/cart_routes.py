from flask import Blueprint, jsonify, request

from auth import current_user, is_admin, require_auth
from checkout_validators import parse_billing_address, parse_payment
from errors import BadRequestError
from managers.cart_manager import VALID_CART_STATUSES, cart_manager
from managers.sales_manager import sales_manager
from validators import (
    get_json_body,
    parse_positive_int,
    reject_unknown_fields,
    require_fields,
)

cart_blueprint = Blueprint("carts", __name__, url_prefix="/carts")


@cart_blueprint.route("", methods=["GET"])
@require_auth()
def get_carts():
    status = request.args.get("status")

    if status is not None and status not in VALID_CART_STATUSES:
        raise BadRequestError(
            f"status must be one of: {', '.join(VALID_CART_STATUSES)}"
        )

    # Admins can list every cart with ?all=true; clients only see theirs.
    include_all_users = is_admin() and request.args.get("all") == "true"

    carts = cart_manager.get_all(current_user(), include_all_users, status)
    return jsonify(carts=carts), 200


@cart_blueprint.route("", methods=["POST"])
@require_auth()
def create_cart():
    return jsonify(cart_manager.create(current_user())), 201


@cart_blueprint.route("/<int:cart_id>", methods=["GET"])
@require_auth()
def get_cart(cart_id):
    return jsonify(cart_manager.get(cart_id, current_user(), is_admin())), 200


@cart_blueprint.route("/<int:cart_id>", methods=["DELETE"])
@require_auth()
def delete_cart(cart_id):
    cart_manager.delete(cart_id, current_user())
    return jsonify(message="Cart deleted successfully"), 200


@cart_blueprint.route("/<int:cart_id>/items", methods=["POST"])
@require_auth()
def add_cart_item(cart_id):
    data = get_json_body()
    reject_unknown_fields(data, {"product_id", "quantity"})
    require_fields(data, ["product_id"])

    product_id = parse_positive_int(data["product_id"], "product_id")
    quantity = parse_positive_int(data.get("quantity", 1), "quantity")

    cart = cart_manager.add_item(cart_id, current_user(), product_id, quantity)
    return jsonify(cart), 200


@cart_blueprint.route("/<int:cart_id>/items/<int:product_id>", methods=["PUT"])
@require_auth()
def update_cart_item(cart_id, product_id):
    data = get_json_body()
    reject_unknown_fields(data, {"quantity"})
    require_fields(data, ["quantity"])

    quantity = parse_positive_int(data["quantity"], "quantity")
    cart = cart_manager.set_item_quantity(cart_id, current_user(), product_id, quantity)
    return jsonify(cart), 200


@cart_blueprint.route("/<int:cart_id>/items/<int:product_id>", methods=["DELETE"])
@require_auth()
def remove_cart_item(cart_id, product_id):
    cart = cart_manager.remove_item(cart_id, current_user(), product_id)
    return jsonify(cart), 200


@cart_blueprint.route("/<int:cart_id>/checkout", methods=["POST"])
@require_auth()
def checkout(cart_id):
    data = get_json_body()
    reject_unknown_fields(data, {"billing_address", "payment"})
    require_fields(data, ["billing_address", "payment"])

    invoice = sales_manager.checkout(
        cart_id,
        current_user(),
        billing_address=parse_billing_address(data["billing_address"], partial=False),
        payment=parse_payment(data["payment"]),
    )
    return jsonify(invoice), 201
