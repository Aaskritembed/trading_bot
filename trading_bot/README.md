# Binance Futures Testnet Trading Bot

A small, well-structured Python CLI that places **MARKET**, **LIMIT** and
**STOP-LIMIT** orders on the **Binance USDT-M Futures Testnet**
(`https://testnet.binancefuture.com`), with full request/response
logging, input validation, and clean CLI output.

---

## 1. What This Project Is

This is a command-line trading bot for Binance's **USDT-Margined
Futures Testnet** — a sandbox version of Binance Futures that uses fake
funds, so you can place real orders against the real exchange engine
without risking money.

You give it an order on the command line (symbol, side, type, quantity,
price), and it:

1. **Validates** everything you typed.
2. **Builds** the exact parameters Binance's API expects.
3. **Signs and sends** the request to Binance's Futures Testnet.
4. **Logs** the request, the response (or error) to a log file.
5. **Prints** a clean summary of what was sent and what came back.

It's split into clear layers (API client, order logic, validation,
logging, CLI) so each piece can be tested/reused independently — this
mirrors how a production trading bot would be structured, just smaller.

---

## 2. How It Works (Architecture & Flow)

```
                    ┌─────────────────────────────────────────────┐
                    │                  cli.py                      │
                    │  - parses CLI args (argparse)                │
                    │  - falls back to interactive prompts         │
                    │  - prints summary / response / success-fail  │
                    └───────────────────┬───────────────────────────┘
                                         │
                                         ▼
                    ┌─────────────────────────────────────────────┐
                    │             bot/validators.py                │
                    │  - checks symbol, side, type, quantity,      │
                    │    price, stopPrice, timeInForce              │
                    │  - raises ValidationError on bad input        │
                    │    (no API call is made if input is invalid)  │
                    └───────────────────┬───────────────────────────┘
                                         │ validated params dict
                                         ▼
                    ┌─────────────────────────────────────────────┐
                    │              bot/orders.py                    │
                    │  - build_order_params(): normalizes input     │
                    │    into Binance's expected param names         │
                    │  - OrderManager.place_order(): sends params    │
                    └───────────────────┬───────────────────────────┘
                                         │ params dict
                                         ▼
                    ┌─────────────────────────────────────────────┐
                    │              bot/client.py                    │
                    │  - BinanceFuturesClient wraps python-binance  │
                    │  - signs request with HMAC-SHA256              │
                    │  - calls futures_create_order(**params)        │
                    │  - logs request + response/error                │
                    └───────────────────┬───────────────────────────┘
                                         │ HTTPS (signed REST request)
                                         ▼
                         Binance Futures Testnet API
                         https://testnet.binancefuture.com
                                         │
                                         ▼
                    ┌─────────────────────────────────────────────┐
                    │           bot/logging_config.py               │
                    │  - every request/response/error written to    │
                    │    logs/trading_bot.log (rotating file)        │
                    └─────────────────────────────────────────────┘
```

**Request lifecycle for one order:**

1. `cli.py` collects `--symbol --side --type --quantity [--price] [--stop-price] [--time-in-force]`.
2. `bot/validators.py` checks each field is the right type/value and
   that LIMIT/STOP orders include a price (and STOP includes a stop
   price). If anything is wrong, the program exits with a clear
   `Input error: ...` message **before** any network call.
3. `bot/orders.build_order_params()` turns the validated input into the
   exact dict Binance expects, e.g.
   `{"symbol": "BTCUSDT", "side": "BUY", "type": "MARKET", "quantity": "0.01"}`.
4. `cli.py` prints this as the **Order Request Summary**.
5. `bot/client.BinanceFuturesClient.create_order()` calls
   `python-binance`'s `futures_create_order(**params)`, which:
   - builds the HTTP request to the Futures Testnet,
   - adds your API key in the `X-MBX-APIKEY` header,
   - appends a `timestamp` and an HMAC-SHA256 `signature` computed from
     your **API secret**,
   - sends it as `POST /fapi/v1/order` (or `/fapi/v1/algoOrder` for
     STOP — see below).
6. The raw JSON response (or exception) is logged to
   `logs/trading_bot.log`.
7. `cli.py` prints the **Order Response** (`orderId`, `status`,
   `executedQty`, `avgPrice`) and a final **SUCCESS**/**FAILED** line.

---

## 3. Binance Futures API — How This Project Uses It

### 3.1 Authentication & Signing

Binance Futures uses **API key + HMAC-SHA256 signed requests**:

- Your `BINANCE_API_KEY` is sent in the `X-MBX-APIKEY` HTTP header.
- Every "signed" endpoint (like placing an order) requires a
  `timestamp` query parameter and a `signature` parameter, where
  `signature = HMAC_SHA256(secret_key, query_string)`.
- `python-binance` (the library this project uses) handles building the
  query string, computing the signature with your `BINANCE_API_SECRET`,
  and attaching the header — none of this is done manually in this
  project's code, but it's what happens under the hood every time
  `bot/client.py` calls `futures_create_order(...)`.

This project never sends your secret key over the network — it's only
used locally to compute the signature.

### 3.2 Base URL (Testnet vs Mainnet)

```python
self._client = Client(api_key, api_secret, testnet=True)
```

Passing `testnet=True` to `python-binance`'s `Client` makes it target:

```
https://testnet.binancefuture.com/fapi
```

instead of the production `https://fapi.binance.com/fapi`. This is the
**only** place the base URL is configured (`bot/client.py`), so the
whole app talks exclusively to the testnet.

### 3.3 Endpoints Used

| Order Type   | python-binance call                         | Underlying REST endpoint     | Notes |
|--------------|----------------------------------------------|-------------------------------|-------|
| `MARKET`     | `client.futures_create_order(...)`            | `POST /fapi/v1/order`          | Executes immediately at the best available price. |
| `LIMIT`      | `client.futures_create_order(...)`            | `POST /fapi/v1/order`          | Rests on the order book until filled or cancelled. |
| `STOP` (bonus) | `client.futures_create_order(type="STOP", ...)` | `POST /fapi/v1/algoOrder` (Algo/Conditional Order API) | Newer `python-binance` versions route `STOP` to Binance's conditional-order endpoint; response uses `algoId`/`algoStatus` instead of `orderId`/`status`. |

All three go through the **same** `bot/client.create_order()` method —
the library decides the exact endpoint based on the `type` parameter.

### 3.4 Order Types Explained

**MARKET** — buy/sell immediately at the current best price.
Required params: `symbol`, `side`, `type=MARKET`, `quantity`.

**LIMIT** — buy/sell only at your specified price or better. Required
params: `symbol`, `side`, `type=LIMIT`, `quantity`, `price`,
`timeInForce` (`GTC` = stays open until cancelled, `IOC` = fill what's
possible immediately then cancel rest, `FOK` = fill the whole order
immediately or cancel entirely).

**STOP** (bonus, stop-limit) — becomes a LIMIT order once the market
price crosses your `stopPrice`. Required params: `symbol`, `side`,
`type=STOP`, `quantity`, `price` (the limit price once triggered),
`stopPrice` (the trigger price), `timeInForce`.

- For a `SELL STOP`, `stopPrice` must be **below** the current market
  price (it's a stop-loss for a long position, or a breakdown-sell
  trigger).
- For a `BUY STOP`, `stopPrice` must be **above** the current market
  price (a breakout-buy trigger).
- If the condition is already true when you submit, Binance rejects the
  order with `APIError(code=-2021): Order would immediately trigger.`

---

## 4. Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance Futures Testnet client wrapper (API layer)
│   ├── orders.py           # Builds order params + sends them (order logic)
│   ├── validators.py       # CLI input validation
│   └── logging_config.py   # Rotating file logger setup
├── cli.py                  # CLI entry point (command layer)
├── logs/
│   └── trading_bot.log     # Created at runtime — full request/response/error log
├── .env                     # Your API credentials (not committed)
├── .env.example             # Template for .env
├── .gitignore
├── requirements.txt
└── README.md
```

| File | Responsibility |
|------|-----------------|
| `bot/client.py` | Thin wrapper around `python-binance`'s `Client`, configured for the Futures Testnet. Owns **all** direct API calls and logs every request/response/error. |
| `bot/orders.py` | `build_order_params()` validates + normalizes CLI input into Binance's parameter names. `OrderManager.place_order()` sends those params via `client.py`. |
| `bot/validators.py` | Pure functions that validate symbol, side, order type, quantity, price, stop price, and time-in-force. Raises `ValidationError` with a human-readable message. |
| `bot/logging_config.py` | Configures the `trading_bot` logger to write to `logs/trading_bot.log` (rotating, max 1MB × 3 backups). |
| `cli.py` | Parses CLI flags (argparse), falls back to interactive prompts, prints the order summary/response/result. |

---

## 5. Setup

### 5.1 Create a Binance Futures Testnet account

1. Go to https://testnet.binancefuture.com and log in with GitHub.
2. Open **API Key** management and generate an API key + secret.

### 5.2 Install dependencies

```bash
cd trading_bot
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

pip install -r requirements.txt
```

### 5.3 Configure credentials

Copy `.env.example` to `.env` and fill in your testnet API key/secret:

```bash
copy .env.example .env   # Windows
# cp .env.example .env   # macOS/Linux
```

```
BINANCE_API_KEY=your_testnet_api_key_here
BINANCE_API_SECRET=your_testnet_api_secret_here
```

> A `.env` is already included in this folder pre-filled with the
> testnet credentials supplied for this assignment. **Never use real
> account API keys here** — only Futures Testnet keys.

---

## 6. Features & Usage

### 6.1 Market order

Executes immediately at the best available price.

```bash
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

Sample output:

```
Order Request Summary
----------------------------------------
  symbol      : BTCUSDT
  side        : BUY
  type        : MARKET
  quantity    : 0.01
----------------------------------------

Order Response
----------------------------------------
  orderId    : 15015404808
  status     : NEW
  executedQty: 0.0000
----------------------------------------

SUCCESS: order placed on Binance Futures Testnet.
```

### 6.2 Limit order

Rests on the order book at your chosen price until filled or cancelled.

```bash
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 30000 --time-in-force GTC
```

Sample output:

```
Order Request Summary
----------------------------------------
  symbol      : BTCUSDT
  side        : SELL
  type        : LIMIT
  quantity    : 0.01
  timeInForce : GTC
  price       : 30000
----------------------------------------

Order Response
----------------------------------------
  orderId    : 15015458932
  status     : NEW
  executedQty: 0.0000
----------------------------------------

SUCCESS: order placed on Binance Futures Testnet.
```

### 6.3 Stop-Limit order (bonus third order type)

Becomes a LIMIT order once the market crosses `--stop-price`.

```bash
# SELL stop: stopPrice must be BELOW current market price
python cli.py --symbol BTCUSDT --side SELL --type STOP --quantity 0.01 --price 49000 --stop-price 50000

# BUY stop: stopPrice must be ABOVE current market price
python cli.py --symbol BTCUSDT --side BUY --type STOP --quantity 0.01 --price 121000 --stop-price 120000
```

Sample output:

```
Order Request Summary
----------------------------------------
  symbol      : BTCUSDT
  side        : SELL
  type        : STOP
  quantity    : 0.01
  timeInForce : GTC
  price       : 49000
  stopPrice   : 50000
----------------------------------------

Order Response
----------------------------------------
  orderId    : 1000000103710525
  status     : NEW
  executedQty: N/A
----------------------------------------

SUCCESS: order placed on Binance Futures Testnet.
```

### 6.4 Interactive mode (bonus enhanced CLI UX)

Run with **no arguments** and the CLI prompts for each field, with the
same validation as the flag-based mode:

```bash
python cli.py
```

```
No order details supplied on the command line - switching to interactive mode.
Press Ctrl+C at any time to cancel.

Symbol (e.g. BTCUSDT): BTCUSDT
Side (BUY/SELL): BUY
Order type (MARKET/LIMIT/STOP): MARKET
Quantity: 0.01
```

For `LIMIT`/`STOP` it additionally asks for `Price`, `Time in force`,
and (for `STOP`) `Stop price`.

### 6.5 CLI Reference

| Flag              | Required for      | Description                                  |
|-------------------|--------------------|-----------------------------------------------|
| `--symbol`        | always             | Futures pair, e.g. `BTCUSDT`                  |
| `--side`          | always             | `BUY` or `SELL`                                |
| `--type`          | always             | `MARKET`, `LIMIT` or `STOP`                    |
| `--quantity`      | always             | Order quantity (base asset units)              |
| `--price`         | `LIMIT`, `STOP`    | Limit price                                    |
| `--stop-price`    | `STOP`             | Trigger price for the stop-limit order         |
| `--time-in-force` | `LIMIT`, `STOP`    | `GTC` (default), `IOC` or `FOK`                |

Run `python cli.py --help` to see this from argparse directly.

---

## 7. Output Format

For every order the CLI prints three sections:

1. **Order Request Summary** – the exact parameters sent to Binance
   (this is the `params` dict built by `bot/orders.build_order_params`).
2. **Order Response** – `orderId`, `status`, `executedQty`, and
   `avgPrice` (when available) from Binance's JSON response.
3. A final **`SUCCESS: order placed on Binance Futures Testnet.`** or
   **`FAILED: <reason>`** line.

---

## 8. Logging

Every API request, response and error is written to
`logs/trading_bot.log` via the `trading_bot` logger
(`bot/logging_config.py`):

- **Format**: `YYYY-MM-DD HH:MM:SS | LEVEL | message`
- **Rotation**: max 1MB per file, keeps 3 backups
  (`trading_bot.log`, `.log.1`, `.log.2`, `.log.3`)
- **What's logged**:
  - `INFO` — client initialization, the order request dict, the raw
    response dict, and a one-line "Placing X Y order for Z" summary.
  - `ERROR` — Binance API errors, network errors, and validation
    errors, including the full traceback for unexpected failures.

This file is the audit trail required for submission and already
contains real entries from a MARKET order, a LIMIT order, a STOP order,
and a validation error from testing.

---

## 9. Error Handling

| Failure | Where it's caught | What happens |
|---------|--------------------|---------------|
| Invalid/missing input (bad symbol, side, type, quantity; missing price for LIMIT/STOP; missing stop price for STOP) | `bot/validators.py` → `ValidationError` | Printed as `Input error: ...`, **no API call is made**, logged as `ERROR`. |
| Missing/invalid API credentials | `bot/client.py` → `ValueError` | Printed as `FAILED: Missing API credentials...`, logged as `ERROR`. |
| Binance rejects the order (bad symbol, insufficient margin, bad precision, "would immediately trigger", etc.) | `bot/client.py` → `BinanceAPIException` / `BinanceOrderException` | Logged with the exact Binance error code/message, printed as `FAILED: ...`. |
| Network failure (timeout, DNS, connection reset) | `bot/client.py` → `BinanceRequestException` / `requests.exceptions.RequestException` | Logged and printed as `FAILED: ...`. |

---

## 10. Assumptions

- Account uses **One-way position mode** (no `positionSide` parameter
  is sent).
- `STOP` maps to Binance Futures' `STOP` order type (a stop-limit
  order), requiring both `--price` and `--stop-price`. Conditional
  orders are placed via Binance's Algo Order API and return `algoId`/
  `algoStatus` instead of `orderId`/`status`/`executedQty` — the CLI
  prints these under the same labels and shows `executedQty: N/A` for
  STOP orders since they haven't filled yet.
- For a `SELL STOP` order, `--stop-price` must be **below** the current
  market price (and for `BUY STOP`, above it), otherwise Binance
  rejects it with "Order would immediately trigger".
- Quantity/price precision (lot size / tick size) is not auto-corrected
  — use values valid for the chosen symbol per Binance's exchange info,
  or orders will be rejected by the API with a clear error message.
- Default `--time-in-force` is `GTC` for `LIMIT`/`STOP` orders.
- All trading happens on the **Futures Testnet** only
  (`https://testnet.binancefuture.com`); no real funds are involved.

---

## 11. Bonus Features Implemented

- **Third order type**: `STOP` (stop-limit) order support via Binance's
  Algo/Conditional Order API.
- **Enhanced CLI UX**: interactive prompt mode with the same validation
  and error messages as the flag-based mode, used automatically when no
  CLI arguments are supplied.
