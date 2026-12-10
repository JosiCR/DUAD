import re
from datetime import date

from errors import BadRequestError
from models import PAYMENT_CARD, PAYMENT_SINPE
from validators import (
    parse_email,
    parse_text,
    reject_unknown_fields,
    require_fields,
)

PHONE_PATTERN = re.compile(r"^\+?[0-9 -]{8,20}$")
EXPIRATION_PATTERN = re.compile(r"^(0[1-9]|1[0-2])/([0-9]{2})$")

ADDRESS_FIELDS = {
    "full_name": 100,
    "email": 120,
    "phone": 20,
    "address_line": 200,
    "city": 80,
    "province": 80,
    "postal_code": 20,
    "country": 80,
}
REQUIRED_ADDRESS_FIELDS = [
    "full_name", "email", "phone", "address_line", "city", "province", "country",
]


def parse_billing_address(data, partial):
    if not isinstance(data, dict):
        raise BadRequestError("billing_address must be an object")

    reject_unknown_fields(data, ADDRESS_FIELDS)

    if not partial:
        require_fields(data, REQUIRED_ADDRESS_FIELDS)
    elif not data:
        raise BadRequestError("Send at least one billing_address field to update")

    parsed = {}

    for field, max_length in ADDRESS_FIELDS.items():
        if field not in data:
            continue

        if field == "email":
            parsed[field] = parse_email(data[field], "billing_address.email")
        elif field == "postal_code":
            parsed[field] = parse_text(
                data[field], "billing_address.postal_code", max_length, required=False
            )
        else:
            parsed[field] = parse_text(
                data[field], f"billing_address.{field}", max_length
            )

    if "phone" in parsed and not PHONE_PATTERN.match(parsed["phone"]):
        raise BadRequestError("billing_address.phone must be a valid phone number")

    return parsed


def parse_payment(data):
    if not isinstance(data, dict):
        raise BadRequestError("payment must be an object")

    method = data.get("method")

    if method == PAYMENT_CARD:
        return parse_card_payment(data)

    if method == PAYMENT_SINPE:
        return parse_sinpe_payment(data)

    raise BadRequestError(f"payment.method must be '{PAYMENT_CARD}' or '{PAYMENT_SINPE}'")


def parse_card_payment(data):
    reject_unknown_fields(data, {"method", "card_holder", "card_number", "expiration", "cvv"})
    require_fields(data, ["card_holder", "card_number", "expiration", "cvv"])

    card_holder = parse_text(data["card_holder"], "payment.card_holder", 100)

    card_number = data["card_number"]
    if not isinstance(card_number, str):
        raise BadRequestError("payment.card_number must be text")

    card_number = card_number.replace(" ", "").replace("-", "")
    if not card_number.isdigit() or not 13 <= len(card_number) <= 19:
        raise BadRequestError("payment.card_number must have 13 to 19 digits")

    if not passes_luhn_check(card_number):
        raise BadRequestError("payment.card_number is not a valid card number")

    expiration = data["expiration"]
    match = EXPIRATION_PATTERN.match(expiration) if isinstance(expiration, str) else None
    if match is None:
        raise BadRequestError("payment.expiration must use the MM/YY format")

    if is_card_expired(int(match.group(1)), 2000 + int(match.group(2))):
        raise BadRequestError("The card is expired")

    cvv = data["cvv"]
    if not isinstance(cvv, str) or not cvv.isdigit() or len(cvv) not in (3, 4):
        raise BadRequestError("payment.cvv must have 3 or 4 digits")

    # Only the last 4 digits are saved. The CVV is never stored.
    return {
        "method": PAYMENT_CARD,
        "card_holder": card_holder,
        "card_last_four": card_number[-4:],
    }


def parse_sinpe_payment(data):
    reject_unknown_fields(data, {"method", "sinpe_phone", "sinpe_reference"})
    require_fields(data, ["sinpe_phone", "sinpe_reference"])

    sinpe_phone = data["sinpe_phone"]
    if not isinstance(sinpe_phone, str) or not re.fullmatch(r"[0-9]{8}", sinpe_phone):
        raise BadRequestError("payment.sinpe_phone must have 8 digits")

    return {
        "method": PAYMENT_SINPE,
        "sinpe_phone": sinpe_phone,
        "sinpe_reference": parse_text(
            data["sinpe_reference"], "payment.sinpe_reference", 50
        ),
    }


def passes_luhn_check(card_number):
    """Standard checksum used by Visa, Mastercard, etc."""
    total = 0

    for position, digit in enumerate(reversed(card_number)):
        number = int(digit)

        if position % 2 == 1:
            number *= 2
            if number > 9:
                number -= 9

        total += number

    return total % 10 == 0


def is_card_expired(month, year):
    today = date.today()
    return (year, month) < (today.year, today.month)
