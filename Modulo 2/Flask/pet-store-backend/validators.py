import re
from decimal import Decimal, InvalidOperation

from flask import request

from errors import BadRequestError

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def get_json_body():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        raise BadRequestError("A JSON body is required")

    return data


def reject_unknown_fields(data, allowed_fields):
    unknown_fields = sorted(set(data) - set(allowed_fields))

    if unknown_fields:
        raise BadRequestError(f"Unknown fields: {', '.join(unknown_fields)}")


def require_fields(data, required_fields):
    missing_fields = [field for field in required_fields if field not in data]

    if missing_fields:
        raise BadRequestError(
            f"Missing required fields: {', '.join(missing_fields)}"
        )


def parse_text(value, field_name, max_length, required=True):
    if value is None and not required:
        return ""

    if not isinstance(value, str) or (required and not value.strip()):
        raise BadRequestError(f"{field_name} must be a non-empty text")

    value = value.strip()

    if len(value) > max_length:
        raise BadRequestError(
            f"{field_name} must have at most {max_length} characters"
        )

    return value


def parse_email(value, field_name="email"):
    email = parse_text(value, field_name, 120).lower()

    if not EMAIL_PATTERN.match(email):
        raise BadRequestError(f"{field_name} must be a valid email")

    return email


def parse_password(value):
    if not isinstance(value, str) or len(value) < 8:
        raise BadRequestError("password must have at least 8 characters")

    return value


def parse_positive_int(value, field_name):
    # bool is a subclass of int, so True/False must be rejected explicitly.
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise BadRequestError(f"{field_name} must be a positive integer")

    return value


def parse_non_negative_int(value, field_name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise BadRequestError(f"{field_name} must be an integer of 0 or more")

    return value


def parse_price(value, field_name="price"):
    if isinstance(value, bool):
        raise BadRequestError(f"{field_name} must be a positive number")

    try:
        price = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise BadRequestError(f"{field_name} must be a positive number")

    if not price.is_finite() or price <= 0:
        raise BadRequestError(f"{field_name} must be a positive number")

    if price.as_tuple().exponent < -2:
        raise BadRequestError(f"{field_name} can have at most 2 decimals")

    return price


def parse_query_int(name):
    value = request.args.get(name)

    if value is None or value == "":
        return None

    if not value.isdigit() or int(value) <= 0:
        raise BadRequestError(f"{name} must be a positive integer")

    return int(value)
