#!/usr/bin/env python3
"""Offline replay of LevelBreakoutStrategy on cached OHLCV data."""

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
from strategies.futures_strategies import LevelBreakoutStrategy

DATA_DIR = Path("data/ohlcv")
SYMBOL = "BTC/USDT"
ENTRY_TIMEFRAME = "5m"
HIGHER_TIMEFRAMES = ["1h", "4h", "1d"]
MAX_BARS = 1500


@dataclass
class OfflineData:
    frames: Dict[str, pd.DataFrame]


class OfflineExchangeManager:
    def __init__(self, config: ConfigManager, data: OfflineData):
        self.config = config
        self.data = data
        self.current_index: int = 0

    async def get_ticker(self, symbol: str) -> Dict[str, float]:
        row = self.data.frames[ENTRY_TIMEFRAME].iloc[self.current_index]
        return {"quoteVolume": 500_000_000, "last": float(row["close"])}

    async def get_ohlcv(self, symbol: str, timeframe: str, limit: int) -> List[List[float]]:
        frame = self.data.frames[timeframe]
        if timeframe == ENTRY_TIMEFRAME:
            start = max(0, self.current_index - limit + 1)
            window = frame.iloc[start : self.current_index + 1]
        else:
            reference = self.data.frames[ENTRY_TIMEFRAME].iloc[self.current_index]["timestamp"]
            filtered = frame[frame["timestamp"] <= reference]
            window = filtered.tail(limit)
        return window[["timestamp", "open", "high", "low", "close", "volume"]].values.tolist()

    async def get_order_book(self, symbol: str, limit: int = 20):
        return {}

    async def get_market_sentiment(self, symbol: str) -> Dict[str, str]:
        return {}


async def main() -> None:
    config = ConfigManager()
    data_frames: Dict[str, pd.DataFrame] = {}
    for timeframe in [ENTRY_TIMEFRAME] + HIGHER_TIMEFRAMES:
        filename = f"{SYMBOL.replace('/', '_')}_{timeframe}_30d.csv"
        path = DATA_DIR / filename
        if not path.exists():
            raise SystemExit(f"Missing cached data {path}")
        df = pd.read_csv(path)
        data_frames[timeframe] = df

    offline_data = OfflineData(frames=data_frames)
    manager = OfflineExchangeManager(config, offline_data)

    strategy_cfg = config.get_strategy_config("level_breakout") or {}
    strategy = LevelBreakoutStrategy("LevelBreakoutOffline", strategy_cfg, manager)

    entry_df = data_frames[ENTRY_TIMEFRAME]
    signals = []
    start_index = strategy.entry_lookback
    for idx in range(start_index, min(len(entry_df), MAX_BARS)):
        manager.current_index = idx
        analysis = await strategy.analyze(SYMBOL)
        signal = analysis.get("entry_signal") if analysis else None
        if signal:
            signals.append(
                {
                    "timestamp": signal.get("timestamp"),
                    "direction": signal.get("direction"),
                    "price": signal.get("current_price"),
                    "level": signal.get("level"),
                    "strength": signal.get("strength"),
                    "volume_confirmation": signal.get("volume_confirmation"),
                }
            )

    print(f"Offline replay completed. Signals found: {len(signals)}\n")
    for entry in signals[:10]:
        ts = entry["timestamp"].strftime("%Y-%m-%d %H:%M") if entry["timestamp"] else "n/a"
        print(
            f"{ts} | {entry['direction']} | price {entry['price']:.2f} | "
            f"level {entry['level']:.2f} | strength {entry['strength']:.2f} | "
            f"volume x{entry['volume_confirmation']:.2f}"
        )

    if len(signals) > 10:
        print("...")


if __name__ == "__main__":
    asyncio.run(main())
