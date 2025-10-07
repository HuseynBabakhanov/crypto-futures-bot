#!/usr/bin/env python3
"""Offline replay for TrendVolumeExpansionStrategy on cached OHLCV data."""

import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.append(str(ROOT_DIR))

from config.config_manager import ConfigManager
from strategies.futures_strategies import TrendVolumeExpansionStrategy

DATA_DIR = Path("data/ohlcv")
SYMBOL = "BTC/USDT"
TREND_TIMEFRAMES = ["4h", "1h"]
ENTRY_TIMEFRAME = "15m"
EXECUTION_TIMEFRAME = "5m"
MAX_BARS = 1500


@dataclass
class OfflineData:
    frames: Dict[str, pd.DataFrame]


class OfflineExchangeManager:
    """Minimal exchange manager feeding historical candles to the strategy."""

    def __init__(self, config: ConfigManager, data: OfflineData):
        self.config = config
        self.data = data
        self.current_index: int = 0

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
            window = frame.iloc[start : self.current_index + 1]
        else:
            reference_ts = self.data.frames[ENTRY_TIMEFRAME].iloc[self.current_index]["timestamp"]
            filtered = frame[frame["timestamp"] <= reference_ts]
            window = filtered.tail(limit)
        return window[["timestamp", "open", "high", "low", "close", "volume"]].values.tolist()

    async def get_order_book(self, symbol: str, limit: int = 20):
        return {}


async def main() -> None:
    config = ConfigManager()

    timeframes = TREND_TIMEFRAMES + [ENTRY_TIMEFRAME, EXECUTION_TIMEFRAME]
    # Preserve order while removing duplicates
    seen = set()
    ordered_timeframes = []
    for tf in timeframes:
        if tf not in seen:
            ordered_timeframes.append(tf)
            seen.add(tf)

    data_frames: Dict[str, pd.DataFrame] = {}
    for timeframe in ordered_timeframes:
        filename = f"{SYMBOL.replace('/', '_')}_{timeframe}_30d.csv"
        path = DATA_DIR / filename
        if not path.exists():
            raise SystemExit(f"Missing cached data {path}")
        df = pd.read_csv(path)
        if "timestamp" not in df.columns:
            raise SystemExit(f"{path} must contain a 'timestamp' column in milliseconds")
        data_frames[timeframe] = df

    offline_data = OfflineData(frames=data_frames)
    manager = OfflineExchangeManager(config, offline_data)

    strategy_config = config.get("strategies.trend_volume", {})
    strategy = TrendVolumeExpansionStrategy("TrendVolumeExpansionOffline", strategy_config, manager)

    entry_df = data_frames[ENTRY_TIMEFRAME]
    signals = []
    start_index = strategy.lookback_entry
    for idx in range(start_index, min(len(entry_df), MAX_BARS)):
        manager.current_index = idx
        analysis = await strategy.analyze(SYMBOL)
        if not analysis:
            continue
        signal = analysis.get("entry_signal")
        if not signal:
            continue

        signals.append(
            {
                "timestamp": analysis.get("timestamp"),
                "direction": signal.get("direction"),
                "price": signal.get("entry_price"),
                "stop": signal.get("stop"),
                "target": signal.get("target"),
                "rr": analysis.get("risk_context", {}).get("reward_to_risk"),
                "volume_spike": signal.get("volume_spike_percent"),
                "pattern": analysis.get("price_action", {}).get("pattern"),
            }
        )

    print(f"Replay finished. Signals detected: {len(signals)}\n")
    for entry in signals[:10]:
        ts = entry["timestamp"].strftime("%Y-%m-%d %H:%M") if entry["timestamp"] else "n/a"
        rr = f"{entry['rr']:.2f}" if entry["rr"] is not None else "-"
        spike = f"{entry['volume_spike']:.1f}%" if entry["volume_spike"] is not None else "-"
        print(
            f"{ts} | {entry['direction']} | price {entry['price']:.4f} | "
            f"stop {entry['stop']:.4f} | target {entry['target']:.4f} | "
            f"R:R {rr} | volume {spike} | pattern {entry['pattern'] or '-'}"
        )

    if len(signals) > 10:
        print("...")


if __name__ == "__main__":
    asyncio.run(main())
