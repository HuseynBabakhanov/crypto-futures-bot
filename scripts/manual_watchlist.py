#!/usr/bin/env python3
"""Manual watchlist builder to support discretionary intraday workflow."""

import argparse
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.config_manager import ConfigManager
from exchanges.binance_futures import BinanceFuturesManager


def _format_usd(value: Optional[float]) -> str:
    if value is None:
        return "n/a"
    return f"${value:,.2f}"


def _format_pct(value: Optional[float]) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.2f}%"


async def build_watchlist(update_config: bool, output: Path, min_volume_override: Optional[float] = None) -> List[Dict[str, Any]]:
    config = ConfigManager()
    manager = BinanceFuturesManager(config)

    try:
        await manager.test_connection()

        watchlist_cfg = config.get_manual_watchlist_settings() or {}
        min_volume = float(min_volume_override or watchlist_cfg.get("min_volume_24h", 300_000_000))
        max_pairs = int(watchlist_cfg.get("max_pairs", 12))
        exclude = {symbol.upper() for symbol in watchlist_cfg.get("exclude_heavy_pairs", [])}
        volatility_floor = float(watchlist_cfg.get("volatility_floor", 0.0))

        tickers = await manager.exchange.fetch_tickers()
        candidates: List[Dict[str, Any]] = []

        for symbol, ticker in tickers.items():
            if not symbol.endswith("/USDT"):
                continue
            if symbol.upper() in exclude:
                continue

            volume = ticker.get("quoteVolume")
            if not volume or float(volume) < min_volume:
                continue

            price = float(ticker.get("last") or 0)
            change_pct = float(ticker.get("percentage") or 0)
            high = float(ticker.get("high") or 0)
            low = float(ticker.get("low") or 0)
            daily_range_pct = ((high - low) / low) if low else None

            if daily_range_pct is not None and daily_range_pct < volatility_floor:
                continue

            candidates.append(
                {
                    "symbol": symbol,
                    "volume_24h": float(volume),
                    "price": price,
                    "change_24h_pct": change_pct,
                    "daily_range_pct": daily_range_pct,
                }
            )

        candidates.sort(key=lambda item: item["volume_24h"], reverse=True)
        watchlist = candidates[:max_pairs]
        symbols = [item["symbol"] for item in watchlist]

        snapshot = {
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "min_volume_24h": min_volume,
            "max_pairs": max_pairs,
            "exclude": sorted(exclude),
            "volatility_floor": volatility_floor,
            "pairs": watchlist,
        }

        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")

        print("Watchlist candidates:")
        for item in watchlist:
            volume_str = _format_usd(item["volume_24h"])
            change_str = f"{item['change_24h_pct']:.2f}%"
            range_str = _format_pct(item.get("daily_range_pct"))
            print(f" - {item['symbol']}: volume {volume_str}, change {change_str}, range {range_str}")

        print(f"Saved watchlist snapshot to {output}")

        if update_config:
            config.set("pairs", symbols)
            config.save_config()
            print(f"Updated config.json pairs: {', '.join(symbols)}")

        return watchlist

    finally:
        await manager.close()


async def async_main(args: argparse.Namespace) -> None:
    output_path = Path(args.output)
    await build_watchlist(update_config=args.update_config, output=output_path, min_volume_override=args.min_volume)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate intraday watchlist from Binance Futures liquidity")
    parser.add_argument("--output", default="data/manual_watchlist.json", help="Path to save the watchlist snapshot")
    parser.add_argument("--update-config", action="store_true", help="Update config.json pairs with the generated watchlist")
    parser.add_argument("--min-volume", type=float, default=None, help="Override minimum 24h quote volume filter")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    asyncio.run(async_main(args))


if __name__ == "__main__":
    main()
