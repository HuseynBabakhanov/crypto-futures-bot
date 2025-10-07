import asyncio
import json
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional, Set, Tuple
from datetime import datetime, timedelta

import pandas as pd

sys_path = Path(__file__).resolve().parents[1]
import sys
if str(sys_path) not in sys.path:
    sys.path.append(str(sys_path))

from config.config_manager import ConfigManager  # noqa: E402
from exchanges.binance_futures import BinanceFuturesManager  # noqa: E402
from strategies.futures_strategies import LevelBreakoutStrategy  # noqa: E402

TIMEFRAME_MINUTES: Dict[str, int] = {
    "1m": 1,
    "3m": 3,
    "5m": 5,
    "15m": 15,
    "30m": 30,
    "1h": 60,
    "2h": 120,
    "4h": 240,
    "6h": 360,
    "12h": 720,
    "1d": 1440,
}

LEVEL_PAIRS = ["BTC/USDT", "ETH/USDT", "BNB/USDT", "SOL/USDT", "XRP/USDT"]
HISTORY_DAYS_LEVEL = 30
FEE_PER_SIDE = 0.0004
POSITION_FRACTION = 0.10
INITIAL_CAPITAL = 100.0
CACHE_DIR = Path("data/ohlcv")
RESULTS_DIR = Path("data/backtests")
RESULTS_FILE = RESULTS_DIR / "level_breakout_summary.json"
TRADES_CSV = RESULTS_DIR / "level_breakout_trades.csv"


def timeframe_to_millis(timeframe: str) -> int:
    return TIMEFRAME_MINUTES[timeframe] * 60 * 1000


async def fetch_history(
    manager: BinanceFuturesManager,
    symbol: str,
    timeframe: str,
    days: int,
) -> List[List[float]]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / f"{symbol.replace('/', '_')}_{timeframe}_{days}d.csv"

    if cache_path.exists():
        df = pd.read_csv(cache_path)
        if not df.empty:
            last_ts = int(df["timestamp"].iloc[-1])
            last_dt = datetime.utcfromtimestamp(last_ts / 1000)
            if datetime.utcnow() - last_dt < timedelta(hours=6):
                return df[["timestamp", "open", "high", "low", "close", "volume"]].values.tolist()

    target_candles = int(days * 24 * 60 / TIMEFRAME_MINUTES[timeframe])
    all_candles: List[List[float]] = []
    since = int((datetime.utcnow() - timedelta(days=days + 5)).timestamp() * 1000)
    limit = 1500

    while len(all_candles) < target_candles:
        batch = await manager.exchange.fetch_ohlcv(symbol, timeframe, since, limit)
        if not batch:
            break
        all_candles.extend(batch)
        since = batch[-1][0] + timeframe_to_millis(timeframe)
        await asyncio.sleep(manager.exchange.rateLimit / 1000)

    if not all_candles:
        return []

    df = pd.DataFrame(
        all_candles,
        columns=["timestamp", "open", "high", "low", "close", "volume"],
    ).drop_duplicates(subset="timestamp", keep="last").sort_values("timestamp")
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(cache_path, index=False)
    return df[["timestamp", "open", "high", "low", "close", "volume"]].values.tolist()


def net_return(raw_return: float) -> float:
    return raw_return - 2 * FEE_PER_SIDE


def compute_equity_curve(returns: List[float], initial: float = INITIAL_CAPITAL) -> List[float]:
    equity = initial
    curve = [equity]
    for trade_ret in returns:
        position = equity * POSITION_FRACTION
        equity += position * trade_ret
        curve.append(equity)
    return curve


async def backtest_level_breakout(
    manager: BinanceFuturesManager,
    config: ConfigManager,
    symbol: str,
    days: int = HISTORY_DAYS_LEVEL,
) -> Dict[str, Any]:
    cfg = config.get_strategy_config("level_breakout")
    strategy = LevelBreakoutStrategy("LevelBreakoutTest", dict(cfg), manager)

    entry_candles = await fetch_history(manager, symbol, strategy.entry_timeframe, days)
    if not entry_candles:
        return {"symbol": symbol, "signals": []}
    entry_df = strategy._prepare_entry_dataframe(entry_candles)

    level_data: Dict[str, pd.DataFrame] = {}
    for timeframe in strategy.level_timeframes:
        candles = await fetch_history(manager, symbol, timeframe, days)
        if not candles:
            continue
        level_df = strategy._prepare_level_dataframe(candles)
        level_data[timeframe] = level_df[level_df["timestamp"] <= entry_df["timestamp"].iloc[-1]]

    if not level_data:
        return {"symbol": symbol, "signals": []}

    signals: List[Dict[str, Any]] = []
    seen_signals: Set[Tuple[str, str]] = set()
    timestamps = entry_df["timestamp"].values

    for idx in range(strategy.entry_lookback, len(entry_df)):
        current_ts = pd.Timestamp(timestamps[idx])
        entry_slice = entry_df.iloc[: idx + 1].copy()

        sliced_levels = {
            tf: df[df["timestamp"] <= current_ts]
            for tf, df in level_data.items()
        }
        support_levels, resistance_levels = strategy._build_levels(sliced_levels)
        if not support_levels and not resistance_levels:
            continue

        entry_signal = strategy._detect_entry_retest(entry_slice, support_levels, resistance_levels)
        if not entry_signal:
            continue

        key = (entry_signal["direction"], entry_signal["timestamp"].isoformat())
        if key in seen_signals:
            continue
        seen_signals.add(key)

        direction = entry_signal["direction"]
        entry_price = entry_signal["current_price"]
        stop_price = entry_signal["stop"]
        target_price = entry_signal["target"]

        exit_price = entry_price
        exit_reason = "timeout"
        bars_held = 0

        for jdx in range(idx + 1, len(entry_df)):
            next_row = entry_df.iloc[jdx]
            high = float(next_row["high"])
            low = float(next_row["low"])
            close = float(next_row["close"])
            bars_held += 1

            if direction == "long":
                if low <= stop_price:
                    exit_price = stop_price
                    exit_reason = "stop"
                    break
                if high >= target_price:
                    exit_price = target_price
                    exit_reason = "target"
                    break
            else:
                if high >= stop_price:
                    exit_price = stop_price
                    exit_reason = "stop"
                    break
                if low <= target_price:
                    exit_price = target_price
                    exit_reason = "target"
                    break

            if bars_held >= strategy.max_hold_bars:
                exit_price = close
                exit_reason = "timeout"
                break
        else:
            exit_price = float(entry_df.iloc[-1]["close"])
            exit_reason = "timeout"

        if direction == "long":
            raw = (exit_price - entry_price) / entry_price
        else:
            raw = (entry_price - exit_price) / entry_price

        signals.append(
            {
                "symbol": symbol,
                "timestamp": entry_signal["timestamp"].isoformat(),
                "direction": direction,
                "entry": entry_price,
                "exit": exit_price,
                "raw_return": raw,
                "net_return": net_return(raw),
                "stop": stop_price,
                "target": target_price,
                "exit_reason": exit_reason,
                "bars": bars_held,
                "volume_confirmation": entry_signal.get("volume_confirmation", 1.0),
                "level": entry_signal.get("level"),
                "sources": entry_signal.get("sources", []),
            }
        )

    return {"symbol": symbol, "signals": signals}


def summarize_returns(signals: List[Dict[str, Any]]) -> Dict[str, float]:
    if not signals:
        return {"count": 0, "mean": 0.0, "median": 0.0, "win_rate": 0.0}
    returns = [s["net_return"] for s in signals]
    sorted_returns = sorted(returns)
    median_val = sorted_returns[len(sorted_returns) // 2]
    wins = sum(1 for r in returns if r > 0)
    return {
        "count": len(returns),
        "mean": mean(returns),
        "median": median_val,
        "win_rate": wins / len(returns),
    }


async def main() -> None:
    config = ConfigManager()
    manager = BinanceFuturesManager(config)

    if not await manager.test_connection():
        print("Failed to connect to Binance Futures. Abort backtest.")
        return

    level_results: List[Dict[str, Any]] = []

    try:
        for symbol in LEVEL_PAIRS:
            result = await backtest_level_breakout(manager, config, symbol)
            level_results.append(result)
    finally:
        await manager.close()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    trades = [trade for result in level_results for trade in result.get("signals", [])]
    if trades:
        trades_df = pd.DataFrame(trades)
        trades_df.to_csv(TRADES_CSV, index=False)

    summary = {
        result["symbol"]: summarize_returns(result.get("signals", []))
        for result in level_results
    }
    all_returns = [trade["net_return"] for trade in trades]
    total_summary = summarize_returns(trades)

    print("\n=== Level Breakout ===")
    for symbol, metrics in summary.items():
        if metrics["count"] == 0:
            print(f"{symbol}: no signals")
        else:
            print(
                f"{symbol}: {metrics['count']} signals | mean {metrics['mean']:.4%} | "
                f"median {metrics['median']:.4%} | win rate {metrics['win_rate']:.2%}"
            )
    if all_returns:
        print(
            f"TOTAL: {total_summary['count']} signals | mean {total_summary['mean']:.4%} | "
            f"median {total_summary['median']:.4%} | win rate {total_summary['win_rate']:.2%}"
        )
    else:
        print("TOTAL: no signals")

    equity_curve = compute_equity_curve(all_returns)
    print(
        f"\nEquity (start {INITIAL_CAPITAL}$, risk {POSITION_FRACTION:.0%}): {equity_curve[-1]:.2f}$"
    )

    payload = {
        "generated_at": datetime.utcnow().isoformat(),
        "settings": {
            "history_days_level": HISTORY_DAYS_LEVEL,
            "fee_per_side": FEE_PER_SIDE,
            "position_fraction": POSITION_FRACTION,
            "initial_capital": INITIAL_CAPITAL,
        },
        "per_symbol": summary,
        "total": total_summary,
        "final_equity": equity_curve[-1] if equity_curve else INITIAL_CAPITAL,
    }
    RESULTS_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
