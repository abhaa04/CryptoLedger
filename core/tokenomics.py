"""All ledger arithmetic uses integer base units."""
from decimal import Decimal, InvalidOperation

UNIT = 100_000_000
CAP = 21_000_000 * UNIT


def parse_amount(text: str) -> int:
    """Convert CLX text exactly, without rounding fractions of a unit."""
    if not isinstance(text, str) or "_" in text:
        raise ValueError("Expected CLX text")
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("Invalid CLX amount") from exc
    if not amount.is_finite() or not 0 < amount <= CAP // UNIT:
        raise ValueError("Amount outside supply range")
    if amount.as_tuple().exponent < -8:
        raise ValueError("At most eight decimal places allowed")
    return int(amount * UNIT)


def calculate_fee(amount_units: int) -> int:
    if type(amount_units) is not int or amount_units <= 0:
        raise ValueError("Expected positive integer units")
    return (amount_units + 999) // 1000


def block_reward(height: int, issued_units: int) -> int:
    """A right shift halves the reward with integer truncation each era."""
    if type(height) is not int or height < 1:
        raise ValueError("Invalid height")
    if type(issued_units) is not int or not 0 <= issued_units <= CAP:
        raise ValueError("Invalid issued supply")
    return min(CAP - issued_units, (50 * UNIT) >> ((height - 1) // 100))
