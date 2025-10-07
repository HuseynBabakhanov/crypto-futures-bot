from __future__ import annotations

import csv
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple


@dataclass
class PaperPosition:
    symbol: str
    direction: str
    entry_price: float
    quantity: float
    stop_price: float
    target_price: float
    opened_at: datetime
    strength: Optional[float] = None
    volume_conf: Optional[float] = None
    status: str = field(default="open")
    last_price: float = field(default=0.0)
    closed_at: Optional[datetime] = None
    exit_price: Optional[float] = None
    exit_reason: Optional[str] = None

    @property
    def is_long(self) -> bool:
        return self.direction.lower() == "long"

    def pnl(self) -> Optional[float]:
        if self.exit_price is None:
            return None
        move = (self.exit_price - self.entry_price) if self.is_long else (self.entry_price - self.exit_price)
        return move * self.quantity

    def rr_multiple(self) -> Optional[float]:
        if self.exit_price is None:
            return None
        risk = abs(self.entry_price - self.stop_price)
        if risk == 0:
            return None
        move = (self.exit_price - self.entry_price) if self.is_long else (self.entry_price - self.exit_price)
        return move / risk


class PaperTradingEngine:
    """Simple paper trading helper that tracks positions locally."""

    def __init__(self, config_manager, alert_bot=None) -> None:
        self.config = config_manager
        self.alert_bot = alert_bot

        cfg = self.config.get_trading_config()
        self.enabled = bool(cfg.get("enabled", False))
        self.mode = cfg.get("mode", "paper")
        self.max_positions_per_symbol = int(cfg.get("max_positions_per_symbol", 1))
        self.repeat_cooldown_seconds = int(cfg.get("repeat_cooldown_seconds", 180))
        self.default_position_size = float(cfg.get("default_position_size", 0))
        self.log_path = Path(cfg.get("paper_log_path", "data/paper_trades.csv"))

        self.positions: List[PaperPosition] = []
        self.closed_positions: List[PaperPosition] = []
        self._recent_signals: Dict[Tuple[str, str, float], datetime] = {}

        if self.enabled and self.mode != "paper":
            logging.warning("Trading mode %s не поддерживается, используется paper-mode", self.mode)
        self.enabled = self.enabled and self.mode == "paper"

        if self.enabled:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            if not self.log_path.exists():
                self.log_path.write_text(
                    "symbol,direction,entry_price,quantity,stop,target,opened_at,closed_at,exit_price,reason,pnl,rr\n",
                    encoding="utf-8",
                )

    def attach_alert_bot(self, alert_bot) -> None:
        self.alert_bot = alert_bot

    def _open_positions(self, symbol: str, direction: str) -> List[PaperPosition]:
        direction = direction.lower()
        return [pos for pos in self.positions if pos.symbol == symbol and pos.direction == direction and pos.status == "open"]

    async def handle_signal(self, symbol: str, direction: str, analysis: Dict[str, object]) -> None:
        if not self.enabled:
            return

        entry_signal = analysis.get("entry_signal") or {}
        risk_context = analysis.get("risk_context") or {}

        stop = entry_signal.get("stop")
        target = entry_signal.get("target")
        entry_price = entry_signal.get("current_price") or analysis.get("current_price")
        if entry_price is None or stop is None or target is None:
            return

        quantity = risk_context.get("position_size_contracts") or self.default_position_size
        if not quantity or quantity <= 0:
            return

        if self._open_positions(symbol, direction):
            if len(self._open_positions(symbol, direction)) >= self.max_positions_per_symbol:
                return

        level_price = float(entry_signal.get("level", entry_price))
        key = (symbol, direction.lower(), round(level_price, 6))
        now = datetime.utcnow()
        last_open = self._recent_signals.get(key)
        if last_open and (now - last_open).total_seconds() < self.repeat_cooldown_seconds:
            return
        self._recent_signals[key] = now

        position = PaperPosition(
            symbol=symbol,
            direction=direction.lower(),
            entry_price=float(entry_price),
            quantity=float(quantity),
            stop_price=float(stop),
            target_price=float(target),
            opened_at=now,
            strength=entry_signal.get("strength"),
            volume_conf=entry_signal.get("volume_confirmation"),
            last_price=float(entry_price),
        )
        self.positions.append(position)
        logging.info(
            "PaperTrade OPEN %s %s qty=%.3f entry=%.4f stop=%.4f target=%.4f",
            position.direction,
            symbol,
            position.quantity,
            position.entry_price,
            position.stop_price,
            position.target_price,
        )
        await self._notify_trade_update("Position opened", position)

    async def update_symbol(self, symbol: str, price: float, timestamp: Optional[datetime]) -> None:
        if not self.enabled:
            return
        ts = timestamp or datetime.utcnow()
        for position in list(self.positions):
            if position.symbol != symbol or position.status != "open":
                continue
            position.last_price = price
            exit_reason: Optional[str] = None
            exit_price: Optional[float] = None
            if position.is_long:
                if price <= position.stop_price:
                    exit_reason = "stop"
                    exit_price = position.stop_price
                elif price >= position.target_price:
                    exit_reason = "target"
                    exit_price = position.target_price
            else:
                if price >= position.stop_price:
                    exit_reason = "stop"
                    exit_price = position.stop_price
                elif price <= position.target_price:
                    exit_reason = "target"
                    exit_price = position.target_price
            if exit_reason and exit_price is not None:
                await self._close_position(position, exit_price, exit_reason, ts)

    async def _close_position(
        self,
        position: PaperPosition,
        exit_price: float,
        reason: str,
        timestamp: Optional[datetime],
    ) -> None:
        position.status = "closed"
        position.exit_price = exit_price
        position.exit_reason = reason
        position.closed_at = timestamp or datetime.utcnow()
        self.positions = [pos for pos in self.positions if pos.status == "open"]
        self.closed_positions.append(position)

        pnl_val = position.pnl() or 0.0
        rr_val = position.rr_multiple()
        logging.info(
            "PaperTrade CLOSE %s %s exit=%.4f reason=%s pnl=%.4f rr=%s",
            position.direction,
            position.symbol,
            position.exit_price,
            reason,
            pnl_val,
            f"{rr_val:.2f}" if rr_val is not None else "n/a",
        )
        await self._notify_trade_update("Position closed", position)
        self._append_to_log(position)

    def _append_to_log(self, position: PaperPosition) -> None:
        if not self.log_path:
            return
        try:
            with self.log_path.open("a", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow([
                    position.symbol,
                    position.direction,
                    f"{position.entry_price:.6f}",
                    f"{position.quantity:.6f}",
                    f"{position.stop_price:.6f}",
                    f"{position.target_price:.6f}",
                    position.opened_at.isoformat(),
                    position.closed_at.isoformat() if position.closed_at else "",
                    f"{position.exit_price:.6f}" if position.exit_price is not None else "",
                    position.exit_reason or "",
                    f"{(position.pnl() or 0.0):.6f}",
                    f"{(position.rr_multiple() or 0.0):.4f}",
                ])
        except Exception as exc:
            logging.error("Failed to write paper trade log: %s", exc)

    async def _notify_trade_update(self, title: str, position: PaperPosition) -> None:
        if not self.alert_bot:
            return
        if position.status == "open":
            message_lines = [
                title,
                '',
                f"{position.direction.upper()} {position.symbol}",
                f"Quantity: {position.quantity:.3f}",
                f"Entry: {position.entry_price:.4f}",
                f"Stop: {position.stop_price:.4f}",
                f"Target: {position.target_price:.4f}",
            ]
        else:
            pnl_val = position.pnl() or 0.0
            rr_val = position.rr_multiple()
            rr_text = f"{rr_val:.2f}" if rr_val is not None else "n/a"
            message_lines = [
                title,
                '',
                f"{position.direction.upper()} {position.symbol}",
                f"Exit: {position.exit_price:.4f} ({position.exit_reason})",
                f"PnL: {pnl_val:.4f}",
                f"R:R: {rr_text}",
            ]
        body = "\n".join(message_lines)
        try:
            await self.alert_bot.send_trade_update(body)
        except Exception as exc:
            logging.error("Failed to send trade update: %s", exc)

    async def close(self) -> None:
        for position in list(self.positions):
            await self._close_position(position, position.last_price or position.entry_price, "forced", datetime.utcnow())
