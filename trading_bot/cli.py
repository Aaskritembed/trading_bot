"""Command line entry point for the Binance Futures Testnet trading bot.

Examples
--------
Market order:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

Limit order:
    python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 30000

Stop-limit order (bonus):
    python cli.py --symbol BTCUSDT --side SELL --type STOP --quantity 0.01 --price 29000 --stop-price 29500

Running with no arguments drops into an interactive prompt mode.
"""

import argparse
import os
import sys

from dotenv import load_dotenv

from bot.client import BinanceFuturesClient
from bot.logging_config import setup_logging
from bot.orders import OrderManager, build_order_params
from bot.validators import ValidationError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading-bot",
        description="Place MARKET, LIMIT or STOP-LIMIT orders on Binance Futures Testnet (USDT-M).",
    )
    parser.add_argument("--symbol", help="Trading pair, e.g. BTCUSDT")
    parser.add_argument("--side", type=str.upper, choices=["BUY", "SELL"], help="Order side")
    parser.add_argument(
        "--type", dest="order_type", type=str.upper, choices=["MARKET", "LIMIT", "STOP"],
        help="Order type. STOP places a stop-limit order.",
    )
    parser.add_argument("--quantity", type=float, help="Order quantity in base asset units")
    parser.add_argument("--price", type=float, help="Limit price (required for LIMIT and STOP)")
    parser.add_argument(
        "--stop-price", dest="stop_price", type=float, help="Stop trigger price (required for STOP)"
    )
    parser.add_argument(
        "--time-in-force", dest="time_in_force", type=str.upper, default="GTC",
        choices=["GTC", "IOC", "FOK"], help="Time in force for LIMIT/STOP orders (default: GTC)",
    )
    return parser


def prompt_for_args() -> argparse.Namespace:
    """Interactively collect order details when no CLI flags are supplied."""
    print("No order details supplied on the command line - switching to interactive mode.")
    print("Press Ctrl+C at any time to cancel.\n")

    symbol = input("Symbol (e.g. BTCUSDT): ").strip()
    side = input("Side (BUY/SELL): ").strip()
    order_type = input("Order type (MARKET/LIMIT/STOP): ").strip()
    quantity = input("Quantity: ").strip()

    price = None
    stop_price = None
    time_in_force = "GTC"
    if order_type.upper() in ("LIMIT", "STOP"):
        price = input("Price: ").strip()
        time_in_force = input("Time in force (GTC/IOC/FOK) [GTC]: ").strip() or "GTC"
    if order_type.upper() == "STOP":
        stop_price = input("Stop price: ").strip()

    return argparse.Namespace(
        symbol=symbol,
        side=side,
        order_type=order_type,
        quantity=quantity,
        price=price,
        stop_price=stop_price,
        time_in_force=time_in_force,
    )


def print_order_summary(params: dict) -> None:
    print("\nOrder Request Summary")
    print("-" * 40)
    for key, value in params.items():
        print(f"  {key:<12}: {value}")
    print("-" * 40)


def print_order_response(response: dict) -> None:
    """Print the key fields from Binance's response.

    STOP (stop-limit) orders are placed via Binance's Algo Order API and
    use ``algoId``/``algoStatus`` instead of ``orderId``/``status``.
    """
    print("\nOrder Response")
    print("-" * 40)
    order_id = response.get("orderId", response.get("algoId"))
    status = response.get("status", response.get("algoStatus"))
    executed_qty = response.get("executedQty", "N/A")
    print(f"  orderId    : {order_id}")
    print(f"  status     : {status}")
    print(f"  executedQty: {executed_qty}")
    if response.get("avgPrice") is not None:
        print(f"  avgPrice   : {response.get('avgPrice')}")
    print("-" * 40)


def main() -> int:
    load_dotenv()
    logger = setup_logging()

    parser = build_parser()
    args = parser.parse_args()

    if args.symbol is None:
        try:
            args = prompt_for_args()
        except KeyboardInterrupt:
            print("\nCancelled.")
            return 1

    try:
        params = build_order_params(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
            time_in_force=args.time_in_force,
        )
    except ValidationError as exc:
        logger.error("Validation error: %s", exc)
        print(f"Input error: {exc}")
        return 1

    print_order_summary(params)

    api_key = os.getenv("BINANCE_API_KEY")
    api_secret = os.getenv("BINANCE_API_SECRET")

    try:
        client = BinanceFuturesClient(api_key, api_secret)
        manager = OrderManager(client)
        response = manager.place_order(params)
    except ValueError as exc:
        logger.error("Configuration error: %s", exc)
        print(f"\nFAILED: {exc}")
        return 1
    except Exception as exc:
        logger.exception("Order placement failed")
        print(f"\nFAILED: {exc}")
        return 1

    print_order_response(response)
    print("\nSUCCESS: order placed on Binance Futures Testnet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
