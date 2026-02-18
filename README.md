# XAUUSD Trading Bot

4 independent trading strategies running in parallel with **LIMIT ORDER** support.

## Key Features

### LIVE TRADING
- **Limit Orders**: Places orders at signal candle HIGH
- **30-min Validity**: Orders auto-cancelled if not filled
- **No Market Orders**: All entries via limit orders

### BACKTESTING
- **1-min Breakout**: Uses 1-min close confirmation
- **Historical Simulation**: Tests on past data

## Strategies

| Case | Signal | Entry (Live) | Entry (Backtest) |
|------|--------|--------------|------------------|
| **Case 0** | 9:30 Bullish Pattern | Limit @ 9:30 HIGH | 1-min close > 9:30 HIGH |
| **Case 1** | Candle X | Limit @ X HIGH | 1-min close > X HIGH |
| **Case 2** | Candle Y | Limit @ Y HIGH | 1-min close > Y HIGH |
| **Case 3** | Candle Z | Limit @ Z HIGH | 1-min close > Z HIGH |

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Backtesting
```bash
python main.py backtest --days 30
python main.py backtest --start 2025-01-01 --end 2025-01-31
```

### Live Trading
```bash
# Paper trading (signals only)
python main.py live --mode paper

# Demo account
python main.py live --mode demo

# Real money
python main.py live --mode live
```

## Limit Order Flow (Live Trading)

```
Signal Detected (e.g., Candle X found)
         │
         ▼
Place BUY STOP order at Candle X HIGH
         │
         ├── If price reaches HIGH → Order fills → Trade active
         │
         └── If 30 mins pass → Auto-cancel order
```

## Project Structure

```
XAUUSD_TRADING_BOT/
├── main.py              # Entry point
├── config.py            # Settings
├── core/
│   ├── mt5_connector.py # MT5 + limit orders
│   ├── trade_executor.py
│   └── shared_state.py
├── strategies/
│   ├── case0_strategy.py
│   ├── case1_strategy.py
│   ├── case2_strategy.py
│   └── case3_strategy.py
└── runners/
    ├── live_runner.py   # Limit order management
    └── backtest_runner.py
```

## Requirements

- Windows (MT5 requirement)
- MetaTrader 5 installed
- Python 3.8+
