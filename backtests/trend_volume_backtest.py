#!/usr/bin/env python3
"""Offline profitability check for TrendVolumeExpansionStrategy (extended)."""

import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from config.config_manager import ConfigManager
from strategies.futures_strategies import TrendVolumeExpansionStrategy

DATA_DIR = Path("data/ohlcv")
SYMBOL = "BTC/USDT"
DATA_RANGE = "180d"  # choose between "30d" and "180d"
TREND_TIMEFRAMES = ["4h", "1h"]
ENTRY_TIMEFRAME = "15m"
EXECUTION_TIMEFRAME = "5m"
MAX_BARS = 20000
MAX_HOLD_BARS = 288  # 24 hours on 5m data
FEE_RATE = 0.0004  # taker fee per side (0.04%)


@dataclass
class OfflineData:
    frames: Dict[str, pd.DataFrame]


class OfflineExchangeManager:
    """Feeds cached OHLCV to the strategy and records execution timestamp."""

    def __init__(self, config: ConfigManager, data: OfflineData):
        self.config = config
        self.data = data
        self.current_index: int = 0
        execution_frame = data.frames[EXECUTION_TIMEFRAME].reset_index(drop=True)
        self.execution_frame = execution_frame
        self.exec_ts_to_index = {int(row["timestamp"]): idx for idx, row in execution_frame.iterrows()}
        self.last_execution_timestamp: Optional[int] = None
        self.last_execution_index: Optional[int] = None

    async def get_ticker(self, symbol: str) -> Dict[str, float]:
        entry_row = self.data.frames[ENTRY_TIMEFRAME].iloc[self.current_index]
        return {
            "quoteVolume": 600_000_000,
            "last": float(entry_row["close"]),
            "fundingRate": 0.0001,
            "predictedFundingRate": 0.0001,
        }

    async def get_ohlcv(self, symbol: str, timeframe: str, limit: int) -> List[List[float]]:
        frame = self.data.frames[timeframe]
        if timeframe == ENTRY_TIMEFRAME:
            start = max(0, self.current_index - limit + 1)
            window_df = frame.iloc[start : self.current_index + 1]
        else:
            reference_ts = self.data.frames[ENTRY_TIMEFRAME].iloc[self.current_index]["timestamp"]
            filtered = frame[frame["timestamp"] <= reference_ts]
            window_df = filtered.tail(limit)
            if not window_df.empty:
                exec_ts = int(window_df["timestamp"].iloc[-1])
                self.last_execution_timestamp = exec_ts
                self.last_execution_index = self.exec_ts_to_index.get(exec_ts)
        return window_df[["timestamp", "open", "high", "low", "close", "volume"]].values.tolist()

    async def get_order_book(self, symbol: str, limit: int = 20):
        return {}


def _fee_in_r(entry_price: float, stop: float, fee_rate: float) -> float:
    risk = abs(entry_price - stop)
    if risk == 0:
        return 0.0
    commission = entry_price * fee_rate * 2  # entry + exit
    return commission / risk


def evaluate_trade(
    execution_df: pd.DataFrame,
    start_index: int,
    direction: str,
    entry_price: float,
    stop: float,
    target: float,
    fee_rate: float,
) -> Tuple[str, float, Optional[int], Optional[int]]:
    """Return outcome, net R multiple (after fees), exit_index, hold_bars."""
    if start_index is None or start_index < 0:
        return "invalid", 0.0, None, None

    stop = float(stop)
    target = float(target)
    entry_price = float(entry_price)
    fee_r = _fee_in_r(entry_price, stop, fee_rate)

    for offset, (_, row) in enumerate(
        execution_df.iloc[start_index + 1 : start_index + 1 + MAX_HOLD_BARS].iterrows(),
        start=1,
    ):
        high = float(row["high"])
        low = float(row["low"])
        if direction == "long":
            stop_hit = low <= stop
            target_hit = high >= target
            if stop_hit and target_hit:
                outcome = "stop"
                raw_r = -1.0
            elif stop_hit:
                outcome = "stop"
                raw_r = -1.0
            elif target_hit:
                outcome = "target"
                raw_r = 2.0
            else:
                continue
        else:
            stop_hit = high >= stop
            target_hit = low <= target
            if stop_hit and target_hit:
                outcome = "stop"
                raw_r = -1.0
            elif stop_hit:
                outcome = "stop"
                raw_r = -1.0
            elif target_hit:
                outcome = "target"
                raw_r = 2.0
            else:
                continue

        net_r = raw_r - fee_r
        exit_index = start_index + offset
        return outcome, net_r, exit_index, offset

    # trade still open after max bars -> close at last close
    last_row = execution_df.iloc[start_index]
    exit_price = float(execution_df.iloc[start_index + MAX_HOLD_BARS]["close"] if start_index + MAX_HOLD_BARS < len(execution_df) else execution_df.iloc[-1]["close"])
    if direction == "long":
        raw_r = (exit_price - entry_price) / (entry_price - stop) if entry_price != stop else 0.0
    else:
        raw_r = (entry_price - exit_price) / (stop - entry_price) if entry_price != stop else 0.0
    return "timeout", raw_r - fee_r, None, MAX_HOLD_BARS


async def main() -> None:
    config = ConfigManager()

    timeframes = TREND_TIMEFRAMES + [ENTRY_TIMEFRAME, EXECUTION_TIMEFRAME]
    seen = set()
    ordered_timeframes = []
    for tf in timeframes:
        if tf not in seen:
            ordered_timeframes.append(tf)
            seen.add(tf)

    data_frames: Dict[str, pd.DataFrame] = {}
    for timeframe in ordered_timeframes:
        filename = f"{SYMBOL.replace('/', '_')}_{timeframe}_{DATA_RANGE}.csv"
        path = DATA_DIR / filename
        if not path.exists():
            raise SystemExit(f"Missing cached data {path}")
        df = pd.read_csv(path)
        if "timestamp" not in df.columns:
            raise SystemExit(f"{path} must contain a 'timestamp' column in milliseconds")
        data_frames[timeframe] = df.reset_index(drop=True)

    offline_data = OfflineData(frames=data_frames)
    manager = OfflineExchangeManager(config, offline_data)

    strategy_config = config.get("strategies.trend_volume", {})
    strategy = TrendVolumeExpansionStrategy("TrendVolumeExpansionOffline", strategy_config, manager)

    entry_df = data_frames[ENTRY_TIMEFRAME]
    execution_df = manager.execution_frame

    trades = []
    start_index = strategy.lookback_entry
    processed = 0
    for idx in range(start_index, min(len(entry_df), MAX_BARS)):
        manager.current_index = idx
        analysis = await strategy.analyze(SYMBOL)
        if not analysis:
            continue
        signal = analysis.get("entry_signal")
        if not signal or not signal.get("is_valid"):
            continue

        entry_price = signal.get("entry_price")
        stop = signal.get("stop")
        target = signal.get("target")
        direction = signal.get("direction")
        entry_ts = manager.last_execution_timestamp
        exec_index = manager.last_execution_index

        outcome, net_r, exit_index, hold_bars = evaluate_trade(
            execution_df,
            exec_index,
            direction,
            entry_price,
            stop,
            target,
            FEE_RATE,
        )

        trades.append(
            {
                "entry_index": exec_index,
                "entry_ts": entry_ts,
                "direction": direction,
                "entry_price": entry_price,
                "stop": stop,
                "target": target,
                "outcome": outcome,
                "net_r": net_r,
                "hold_bars": hold_bars,
            }
        )
        processed += 1

    total = len(trades)
    wins = sum(1 for t in trades if t["outcome"] == "target")
    losses = sum(1 for t in trades if t["outcome"] == "stop")
    timeouts = sum(1 for t in trades if t["outcome"] == "timeout")
    invalid = sum(1 for t in trades if t["outcome"] == "invalid")

    net_r_total = sum(t["net_r"] for t in trades)
    avg_net_r = net_r_total / total if total else 0.0

    print("Trend + Volume Expansion backtest summary (approx live conditions)")
    print("--------------------------------------------------------------")
    print(f"Data range: {DATA_RANGE}")
    print(f"Signals processed: {processed}")
    print(f"Trades evaluated: {total}")
    print(f"  Wins:     {wins}")
    print(f"  Losses:   {losses}")
    print(f"  Timeouts: {timeouts}")
    print(f"  Invalid:  {invalid}")
    print(f"Net R multiple (after fees): {net_r_total:.2f}")
    if total:
        print(f"Win rate: {wins / total * 100:.1f}%")
        print(f"Average net R per trade: {avg_net_r:.3f}")
    avg_hold = (
        sum(t["hold_bars"] for t in trades if t["hold_bars"] not in (None, MAX_HOLD_BARS))
        / max(1, sum(1 for t in trades if t["hold_bars"] not in (None, MAX_HOLD_BARS)))
    ) if trades else 0
    print(f"Average hold (bars, excluding timeouts): {avg_hold:.1f}")

    preview = trades[:10]
    if preview:
        print("\nFirst trades:")
        for idx, trade in enumerate(preview, start=1):
            ts = pd.to_datetime(trade["entry_ts"], unit="ms") if trade["entry_ts"] else "n/a"
            r_text = f"{trade['net_r']:.2f}"
            hold_text = (
                f"{trade['hold_bars'] * 5} min"
                if trade["hold_bars"] not in (None, MAX_HOLD_BARS)
                else ("timeout" if trade["outcome"] == "timeout" else "-")
            )
            print(
                f"{idx:02d} | {ts} | {trade['direction']} | outcome {trade['outcome']} | R {r_text} | hold {hold_text}"
            )


if __name__ == "__main__":
    asyncio.run(main())
