from flask import Blueprint, jsonify

from auth import current_user, is_admin, require_admin, require_auth
from checkout_validators import parse_billing_address
from errors import BadRequestError
from managers.sales_manager import sales_manager
from validators import (
    get_json_body,
    parse_positive_int,
    parse_text,
    reject_unknown_fields,
    require_fields,
)

invoice_blueprint = Blueprint("invoices", __name__, url_prefix="/invoices")


@invoice_blueprint.route("", methods=["GET"])
@require_auth()
def get_invoices():
    # Admins see every invoice; clients only see their own purchases.
    invoices = sales_manager.get_invoices(current_user(), include_all_users=is_admin())
    return jsonify(invoices=invoices), 200


@invoice_blueprint.route("/<invoice_number>", methods=["GET"])
@require_auth()
def get_invoice(invoice_number):
    invoice = sales_manager.get_invoice(invoice_number, current_user(), is_admin())
    return jsonify(invoice), 200


@invoice_blueprint.route("/<invoice_number>", methods=["PUT"])
@require_admin()
def update_invoice(invoice_number):
    data = get_json_body()
    reject_unknown_fields(data, {"billing_address"})
    require_fields(data, ["billing_address"])

    billing_address = parse_billing_address(data["billing_address"], partial=True)
    invoice = sales_manager.update_billing_address(invoice_number, billing_address)
    return jsonify(invoice), 200


@invoice_blueprint.route("/<invoice_number>", methods=["DELETE"])
@require_admin()
def delete_invoice(invoice_number):
    sales_manager.delete_invoice(invoice_number)
    return jsonify(message="Invoice voided and stock restored"), 200


@invoice_blueprint.route("/<invoice_number>/returns", methods=["GET"])
@require_auth()
def get_returns(invoice_number):
    invoice = sales_manager.get_invoice(invoice_number, current_user(), is_admin())
    return jsonify(returns=invoice["returns"]), 200


@invoice_blueprint.route("/<invoice_number>/returns", methods=["POST"])
@require_admin()
def create_return(invoice_number):
    data = get_json_body()
    reject_unknown_fields(data, {"items", "reason"})
    require_fields(data, ["items", "reason"])

    items = data["items"]

    if not isinstance(items, list) or not items:
        raise BadRequestError("items must be a non-empty list")

    parsed_items = []
    for item in items:
        if not isinstance(item, dict):
            raise BadRequestError("Each item must be an object")

        reject_unknown_fields(item, {"invoice_item_id", "quantity"})
        require_fields(item, ["invoice_item_id", "quantity"])
        parsed_items.append({
            "invoice_item_id": parse_positive_int(item["invoice_item_id"], "invoice_item_id"),
            "quantity": parse_positive_int(item["quantity"], "quantity"),
        })

    invoice = sales_manager.create_return(
        invoice_number,
        current_user(),
        parsed_items,
        parse_text(data["reason"], "reason", 255),
    )
    return jsonify(invoice), 201
