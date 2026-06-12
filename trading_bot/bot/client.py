"""Binance Futures Testnet client wrapper.

Wraps ``python-binance``'s ``Client`` so the rest of the application
only depends on a small, focused interface. All requests, responses
and errors are logged here so callers don't need to duplicate logging.
"""

import logging

from binance.client import Client
from binance.exceptions import BinanceAPIException, BinanceOrderException, BinanceRequestException
from requests.exceptions import RequestException

logger = logging.getLogger("trading_bot")


class BinanceFuturesClient:
    """Thin wrapper around the Binance USDT-M Futures Testnet API."""

    def __init__(self, api_key: str, api_secret: str):
        if not api_key or not api_secret:
            raise ValueError(
                "Missing API credentials. Set BINANCE_API_KEY and BINANCE_API_SECRET in .env"
            )

        # testnet=True points python-binance at https://testnet.binancefuture.com
        self._client = Client(api_key, api_secret, testnet=True)
        logger.info("Initialized Binance Futures Testnet client (base url: %s)", self._client.FUTURES_URL)

    def create_order(self, **params) -> dict:
        """Send a futures order request and return Binance's response.

        Logs the outgoing request and the raw response (or error) so the
        log file contains a full audit trail of every order attempt.
        """
        logger.info("Order request: %s", params)
        try:
            response = self._client.futures_create_order(**params)
            logger.info("Order response: %s", response)
            return response
        except (BinanceAPIException, BinanceOrderException) as exc:
            logger.error("Binance rejected the order: %s", exc)
            raise
        except (BinanceRequestException, RequestException) as exc:
            logger.error("Network error while contacting Binance: %s", exc)
            raise
