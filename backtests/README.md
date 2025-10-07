# Strategy Backtests

This folder contains helper scripts for quickly validating strategy changes against recent Binance Futures market data.

## `level_false_backtest.py`
- Runs the level breakout strategy across the top liquidity pairs (`BTC/USDT`, `ETH/USDT`, `BNB/USDT`, `SOL/USDT`, `XRP/USDT`).
- Respects the thresholds configured in `config.json` (trend filters, volume confirmation, breakout strength).
- Skips any strategies that are disabled in `config.json` (e.g. the false-breakout module is currently disabled after showing negative expectancy).
- Requires public market data access via `ccxt`; no API keys are needed if `trading.enabled` is `false`.

### Usage
```bash
python backtests/level_false_backtest.py
```
The script prints per-pair signal counts, mean/median 4-hour forward returns, and win rates. Use the results to tune thresholds before enabling live alerts or trading.
