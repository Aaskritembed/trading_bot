"""Logging configuration for the trading bot.

Sets up a single ``trading_bot`` logger that writes every API request,
response and error to a rotating log file under ``logs/``.
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "trading_bot.log"


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Create (or return) the shared ``trading_bot`` logger.

    The logger writes to ``logs/trading_bot.log`` only, keeping the
    console output clean for the CLI's own request/response summaries.
    """
    logger = logging.getLogger("trading_bot")

    if logger.handlers:
        return logger

    logger.setLevel(level)

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger
