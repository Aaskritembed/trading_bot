"""Order construction and placement logic.

``build_order_params`` validates raw CLI input and normalizes it into
the parameter dict expected by Binance's ``futures_create_order``
endpoint. ``OrderManager`` sends that dict to the API client.
"""

import logging

from . import validators
from .client import BinanceFuturesClient

logger = logging.getLogger("trading_bot")


def build_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity,
    price=None,
    stop_price=None,
    time_in_force: str = "GTC",
) -> dict:
    """Validate raw input and build the order parameters for the API call.

    Raises ``validators.ValidationError`` if any field is invalid or a
    required field (price for LIMIT/STOP, stop price for STOP) is missing.
    """
    symbol = validators.validate_symbol(symbol)
    side = validators.validate_side(side)
    order_type = validators.validate_order_type(order_type)
    quantity = validators.validate_quantity(quantity)
    price = validators.validate_price(price, order_type)
    stop_price = validators.validate_stop_price(stop_price, order_type)

    params = {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": validators.format_number(quantity),
    }

    if order_type in ("LIMIT", "STOP"):
        params["timeInForce"] = validators.validate_time_in_force(time_in_force)
        params["price"] = validators.format_number(price)

    if order_type == "STOP":
        params["stopPrice"] = validators.format_number(stop_price)

    return params


class OrderManager:
    """Sends validated order parameters to the Binance Futures Testnet."""

    def __init__(self, client: BinanceFuturesClient):
        self.client = client

    def place_order(self, params: dict) -> dict:
        logger.info(
            "Placing %s %s order for %s (qty=%s)",
            params["type"], params["side"], params["symbol"], params["quantity"],
        )
        return self.client.create_order(**params)
