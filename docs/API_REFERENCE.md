# XAUUSD Trading Bot — API Reference

All Python built-in and third-party methods used in this project.

---

## 📦 MetaTrader5 (`import MetaTrader5 as mt5`)

Connects to the MetaTrader 5 terminal for market data and order execution.

| Method | What It Does | Returns | Used In |
|---|---|---|---|
| `mt5.initialize()` | Connects to the MT5 terminal process | `True` on success, `False` on failure | `mt5_connector.connect()` |
| `mt5.shutdown()` | Disconnects from the MT5 terminal | None | `mt5_connector.disconnect()` |
| `mt5.last_error()` | Gets the last error code and description | `(code, message)` tuple | Error handling throughout |
| `mt5.symbol_info(symbol)` | Gets info about a trading symbol (spread, digits, etc.) | `SymbolInfo` object or `None` | `mt5_connector.connect()` |
| `mt5.symbol_select(symbol, True)` | Makes a symbol visible in Market Watch | `True/False` | `mt5_connector.connect()` |
| `mt5.symbol_info_tick(symbol)` | Gets the latest bid/ask tick for a symbol | `Tick` object with `.bid`, `.ask` | `mt5_connector.get_current_price()` |
| `mt5.account_info()` | Gets account info (balance, equity, margin) | `AccountInfo` object | `mt5_connector.get_account_info()` |
| `mt5.copy_rates_range(symbol, tf, start, end)` | Gets historical OHLC candles between two dates | NumPy array of candle structs | `mt5_connector.get_rates_range()` |
| `mt5.copy_rates_from_pos(symbol, tf, pos, count)` | Gets `count` candles starting from position `pos` (0=current) | NumPy array of candle structs | `mt5_connector.get_latest_candles()` |
| `mt5.order_send(request)` | Sends a trade request (market/limit/modify/cancel) | `OrderSendResult` object | Place orders, cancel, modify SL |
| `mt5.orders_get(symbol=..., ticket=...)` | Gets pending orders (not yet filled) | Tuple of `TradeOrder` or `None` | `is_order_pending()`, `get_pending_orders()` |
| `mt5.positions_get(symbol=..., ticket=...)` | Gets currently open positions | Tuple of `TradePosition` or `None` | `is_order_filled()`, `get_open_positions()` |

### MT5 Constants Used

| Constant | Value | Meaning |
|---|---|---|
| `mt5.TRADE_ACTION_DEAL` | 1 | Instant market execution |
| `mt5.TRADE_ACTION_PENDING` | 5 | Place a pending order |
| `mt5.TRADE_ACTION_SLTP` | 6 | Modify SL/TP of an open position |
| `mt5.TRADE_ACTION_REMOVE` | 8 | Cancel a pending order |
| `mt5.ORDER_TYPE_BUY` | 0 | Buy market order |
| `mt5.ORDER_TYPE_SELL` | 1 | Sell market order |
| `mt5.ORDER_TYPE_BUY_LIMIT` | 2 | Buy when price drops TO this level |
| `mt5.ORDER_TYPE_BUY_STOP` | 4 | Buy when price rises TO this level |
| `mt5.ORDER_TYPE_SELL_LIMIT` | 3 | Sell when price rises TO this level |
| `mt5.ORDER_TYPE_SELL_STOP` | 5 | Sell when price drops TO this level |
| `mt5.ORDER_TIME_GTC` | 0 | Good Till Cancelled |
| `mt5.ORDER_FILLING_IOC` | 1 | Immediate-Or-Cancel fill type |
| `mt5.ORDER_FILLING_RETURN` | 2 | Return fill type (for pending orders) |
| `mt5.TRADE_RETCODE_DONE` | 10009 | Request completed successfully |
| `mt5.TIMEFRAME_M1` | 1 | 1-minute candles |
| `mt5.TIMEFRAME_M30` | 30 | 30-minute candles |
| `mt5.TIMEFRAME_H1` | 60 | 1-hour candles |
| `mt5.TIMEFRAME_D1` | 1440 | Daily candles |

### Candle Data Structure (NumPy structured array)

Each candle returned by `copy_rates_*` has these fields:

| Field | Type | Description |
|---|---|---|
| `candle['time']` | `int` | Unix timestamp (seconds) |
| `candle['open']` | `float` | Open price |
| `candle['high']` | `float` | Highest price |
| `candle['low']` | `float` | Lowest price |
| `candle['close']` | `float` | Close price |
| `candle['tick_volume']` | `int` | Tick volume |
| `candle['spread']` | `int` | Spread at close |
| `candle['real_volume']` | `int` | Real volume |

---

## 📦 openpyxl (`from openpyxl import Workbook`)

Creates Excel `.xlsx` files for backtest results export.

| Method / Class | What It Does | Used In |
|---|---|---|
| `Workbook()` | Creates a new empty Excel workbook | `excel_export.export()` |
| `wb.active` | Returns the default active worksheet | `_create_summary()` |
| `wb.create_sheet("name")` | Creates a new worksheet tab | `_create_trades()` |
| `wb.save("filename.xlsx")` | Saves the workbook to a file | `excel_export.export()` |
| `ws.cell(row, column, value)` | Gets or sets a cell | Writing data to sheets |
| `ws.title = "..."` | Sets the worksheet tab name | `_create_summary()` |
| `ws.column_dimensions['A'].width` | Sets column width | Formatting |
| `Font(bold=True, color='FFFFFF')` | Creates a font style object | Header formatting |
| `PatternFill('solid', fgColor='4472C4')` | Creates a cell fill/background color | Header formatting |

---

## 📦 requests (`import requests`)

Makes HTTP API calls to the Telegram Bot API.

| Method | What It Does | Used In |
|---|---|---|
| `requests.post(url, json=payload, timeout=10)` | Sends a POST request with JSON body | Sending Telegram messages |
| `requests.get(url, timeout=10)` | Sends a GET request | Verifying bot token, polling for `/start` |
| `response.ok` | `True` if status code is 200-299 | Checking if API call succeeded |
| `response.json()` | Parses response body as JSON | Reading Telegram API responses |
| `response.text` | Raw response body as string | Error logging |
| `response.status_code` | HTTP status code (200, 400, etc.) | Debugging |

---

## 🐍 datetime (`from datetime import datetime, timedelta`)

Handles all date/time operations.

| Method | What It Does | Example | Used In |
|---|---|---|---|
| `datetime.now()` | Current local date and time | `2026-02-25 17:30:00` | Order tracking, fill times |
| `datetime.fromtimestamp(ts)` | Converts Unix timestamp to datetime | `datetime.fromtimestamp(1740000000)` | `candle_time()` in time_utils |
| `datetime.strptime(s, fmt)` | Parses a date string | `datetime.strptime("2026-02-25", "%Y-%m-%d")` | CLI date arguments |
| `dt.strftime(fmt)` | Formats datetime as string | `dt.strftime('%H:%M')` → `"17:30"` | Logging trade times |
| `dt.date()` | Extracts just the date part | `datetime.now().date()` | Comparing trading days |
| `dt.hour` | Hour component (0-23) | `15` | Reference candle check |
| `dt.minute` | Minute component (0-59) | `0` | Reference candle check |
| `timedelta(hours=2, minutes=30)` | Represents a time duration | — | UTC offset, order expiry |
| `dt - timedelta(hours=2)` | Subtracts time from a datetime | — | `to_utc2()` conversion |
| `(now - fill_time).total_seconds()` | Difference in seconds between two datetimes | — | Order age calculation |

### Format Codes

| Code | Meaning | Example |
|---|---|---|
| `%Y` | 4-digit year | `2026` |
| `%m` | 2-digit month | `02` |
| `%d` | 2-digit day | `25` |
| `%H` | 24-hour hour | `17` |
| `%M` | Minute | `30` |
| `%S` | Second | `00` |

---

## 🐍 threading (`import threading`)

Runs Telegram notifications in background threads (non-blocking).

| Method | What It Does | Used In |
|---|---|---|
| `threading.Thread(target=fn, args=(...), daemon=True)` | Creates a background thread | `telegram_notifier.send_message()` |
| `thread.start()` | Starts the thread execution | After creating the thread |

`daemon=True` means the thread dies when the main program exits — no hanging threads.

---

## 🐍 argparse (`import argparse`)

Parses CLI arguments like `--days 5` and `--mode demo`.

| Method | What It Does | Used In |
|---|---|---|
| `argparse.ArgumentParser(description=...)` | Creates the CLI parser | `main()` |
| `parser.add_subparsers(dest='command')` | Adds subcommands (`backtest`, `live`) | `main()` |
| `subparsers.add_parser('name', help=...)` | Registers a subcommand | `backtest`, `live` |
| `parser.add_argument('--flag', type=int)` | Adds a CLI option | `--days`, `--risk`, etc. |
| `parser.add_argument('--flag', action='store_true')` | Boolean flag (no value needed) | `--telegram` |
| `parser.add_argument('--flag', choices=[...])` | Restricts to a set of values | `--mode paper/demo/live` |
| `parser.parse_args()` | Parses `sys.argv` and returns namespace | `args.days`, `args.mode` |
| `parser.print_help()` | Prints the help message | When no command given |

---

## 🐍 abc (`from abc import ABC, abstractmethod`)

Abstract Base Classes — forces subclasses to implement certain methods.

| Element | What It Does | Used In |
|---|---|---|
| `ABC` | Base class that makes a class abstract | `BaseStrategy(ABC)` |
| `@abstractmethod` | Marks a method that subclasses MUST implement | `check_signal()`, `reset_state()`, etc. |

If a subclass doesn't implement all `@abstractmethod` methods, Python raises `TypeError` at instantiation.

---

## 🐍 typing (`from typing import Optional, Dict, List`)

Type hints for better code readability and IDE support.

| Type | Meaning | Example |
|---|---|---|
| `Optional[Dict]` | Either a `Dict` or `None` | Return type when something might not exist |
| `Dict` | A dictionary `{key: value}` | `trade: Dict` |
| `List` | A list `[...]` | `future_rates: List` |
| `Any` | Any type at all | Used sparingly |

These are **hints only** — Python doesn't enforce them at runtime.

---

## 🐍 time (`import time`)

Simple time delays.

| Method | What It Does | Used In |
|---|---|---|
| `time.sleep(seconds)` | Pauses execution for N seconds | Live runner loop (5s poll), Telegram setup (2s poll) |

---

## 🐍 os (`import os`)

File system operations.

| Method | What It Does | Used In |
|---|---|---|
| `os.makedirs(path, exist_ok=True)` | Creates directory tree, no error if exists | Creating `results/` folder |
| `os.path.dirname(path)` | Gets parent directory of a path | sys.path setup |
| `os.path.abspath(__file__)` | Gets absolute path of current file | sys.path setup |

---

## 🐍 random (`import random`)

Generates random numbers.

| Method | What It Does | Used In |
|---|---|---|
| `random.randint(100000, 999999)` | Random integer in range (inclusive) | Telegram PIN generation |

---

## 🐍 Built-in Functions Used

| Function | What It Does | Example |
|---|---|---|
| `abs(x)` | Absolute value | `abs(c - o)` for candle body size |
| `min(a, b)` | Smaller of two values | `min(o, c)` for body bottom |
| `max(a, b)` | Larger of two values | `max(o, c)` for body top |
| `round(x, n)` | Rounds to N decimal places | `round(lot_size, 2)` |
| `int(x)` | Converts to integer | `int(candle['time'])` |
| `str(x)` | Converts to string | `str(chat_id)` |
| `len(x)` | Length of a list/array | `len(rates)` |
| `sum(iterable)` | Sum of all items | `sum(t.get('profit', 0) for t in trades)` |
| `enumerate(list, start)` | Iterate with index | `for i, rate in enumerate(rates)` |
| `all(iterable)` | `True` if all items are truthy | `all(l['triggered'] for l in levels)` |
| `reversed(list)` | Iterate in reverse | — |
| `chr(n)` | Character from ASCII code | `chr(65)` → `'A'` for Excel columns |
| `input(prompt)` | Read user input from terminal | Broker timezone, Telegram setup |
| `print(...)` | Output to terminal | Logging everywhere |
| `isinstance(x, type)` | Type check | `isinstance(self.mode, str)` |

---

## 🐍 String Methods Used

| Method | What It Does | Example |
|---|---|---|
| `.strip()` | Removes whitespace from both ends | `input().strip()` |
| `.lower()` | Converts to lowercase | `args.mode.lower()` |
| `.upper()` | Converts to uppercase | `self.mode.upper()` |
| `.startswith(s)` | Checks if string starts with `s` | `text.startswith('/start')` |
| `.split(':')` | Splits string by delimiter | Parsing timezone `"+5:30"` |
| `.replace(old, new)` | Replaces substring | Timezone parsing |
| `f"..."` | f-string formatting | `f"Entry: {price:.2f}"` |
| `"...".join(list)` | Joins list items with separator | `" + ".join(patterns)` |

### Format Specifiers in f-strings

| Specifier | What It Does | Example |
|---|---|---|
| `:.2f` | 2 decimal places | `f"{5168.39:.2f}"` → `"5168.39"` |
| `:,.2f` | 2 decimals + comma separator | `f"${10000:.2f}"` → `"$10,000.00"` |
| `:.0f` | No decimal places | `f"{94.5:.0f}"` → `"95"` |
| `:.1f` | 1 decimal place | `f"{50.0:.1f}"` → `"50.0"` |
| `:02d` | Zero-padded to 2 digits | `f"{9:02d}"` → `"09"` |

---

## 🐍 List/Dict Methods Used

| Method | What It Does | Example |
|---|---|---|
| `list.append(item)` | Adds item to end | `trades.append(trade)` |
| `list.insert(0, item)` | Inserts at position | `sys.path.insert(0, parent)` |
| `dict.get(key, default)` | Gets value with fallback | `trade.get('profit', 0)` |
| `list[::-1]` | Reverses (NumPy-safe) | `candles[::-1]` |
| `list[i:]` | Slice from index to end | `rates[i:]` for future rates |
| `[x for x in list if ...]` | List comprehension with filter | Filtering wins, losses |
