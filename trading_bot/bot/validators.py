"""Input validation helpers for order requests.

Every public function either returns a normalized value or raises
``ValidationError`` with a message suitable for printing to the user.
"""

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP"}
VALID_TIME_IN_FORCE = {"GTC", "IOC", "FOK"}


class ValidationError(ValueError):
    """Raised when CLI input fails validation."""


def validate_symbol(symbol: str) -> str:
    if not symbol or not symbol.isalpha():
        raise ValidationError(
            f"Invalid symbol '{symbol}'. Expected a futures pair like BTCUSDT."
        )
    return symbol.upper()


def validate_side(side: str) -> str:
    if not side:
        raise ValidationError("Side is required (BUY or SELL).")
    side = side.upper()
    if side not in VALID_SIDES:
        raise ValidationError(f"Invalid side '{side}'. Must be one of {sorted(VALID_SIDES)}.")
    return side


def validate_order_type(order_type: str) -> str:
    if not order_type:
        raise ValidationError("Order type is required (MARKET, LIMIT or STOP).")
    order_type = order_type.upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Invalid order type '{order_type}'. Must be one of {sorted(VALID_ORDER_TYPES)}."
        )
    return order_type


def validate_quantity(quantity) -> float:
    try:
        quantity = float(quantity)
    except (TypeError, ValueError):
        raise ValidationError(f"Quantity must be a number, got '{quantity}'.")
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than 0.")
    return quantity


def validate_price(price, order_type: str):
    """Required for LIMIT and STOP orders, ignored otherwise."""
    if order_type not in ("LIMIT", "STOP"):
        return None

    if price is None or price == "":
        raise ValidationError(f"Price is required for {order_type} orders.")
    try:
        price = float(price)
    except (TypeError, ValueError):
        raise ValidationError(f"Price must be a number, got '{price}'.")
    if price <= 0:
        raise ValidationError("Price must be greater than 0.")
    return price


def validate_stop_price(stop_price, order_type: str):
    """Required for STOP orders, ignored otherwise."""
    if order_type != "STOP":
        return None

    if stop_price is None or stop_price == "":
        raise ValidationError("Stop price is required for STOP orders.")
    try:
        stop_price = float(stop_price)
    except (TypeError, ValueError):
        raise ValidationError(f"Stop price must be a number, got '{stop_price}'.")
    if stop_price <= 0:
        raise ValidationError("Stop price must be greater than 0.")
    return stop_price


def validate_time_in_force(time_in_force: str) -> str:
    if not time_in_force:
        return "GTC"
    time_in_force = time_in_force.upper()
    if time_in_force not in VALID_TIME_IN_FORCE:
        raise ValidationError(
            f"Invalid time in force '{time_in_force}'. Must be one of {sorted(VALID_TIME_IN_FORCE)}."
        )
    return time_in_force


def format_number(value: float) -> str:
    """Format a float as a plain decimal string (no scientific notation/trailing zeros)."""
    text = f"{value:.8f}".rstrip("0").rstrip(".")
    return text or "0"
