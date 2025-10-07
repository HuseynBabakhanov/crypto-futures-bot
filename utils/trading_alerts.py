"""
Специализированный Telegram бот для торговых алертов
Отправка сигналов по стратегиям пробоев и ложных выносов
"""

import asyncio
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from telegram import Bot
from telegram.constants import ParseMode


class TradingAlertsBot:
    def __init__(self, config_manager):
        self.config = config_manager
        self.bot_token = self.config.get('telegram.bot_token')
        self.chat_id = self.config.get('telegram.chat_id')
        self.bot = None
        
        if self.bot_token:
            self.bot = Bot(token=self.bot_token)
    
    async def send_level_breakout_alert(self, signal_data: Dict[str, Any]):
        """Отправка алерта о пробое уровня"""
        if not self.bot or not self.chat_id:
            return False
        
        try:
            breakout = signal_data.get('breakout_signal', {})
            symbol = signal_data.get('symbol', 'Unknown')
            current_price = signal_data.get('current_price', 0)
            
            direction_emoji = "🟢" if breakout.get('direction') == 'long' else "🔴"
            direction_text = "LONG 📈" if breakout.get('direction') == 'long' else "SHORT 📉"
            breakout_type = "ПРОБОЙ ВВЕРХ" if breakout.get('type') == 'breakout_up' else "ПРОБОЙ ВНИЗ"
            
            message = f"""
{direction_emoji} <b>СИГНАЛ: {breakout_type}</b>

💰 <b>Пара:</b> {symbol}
📊 <b>Направление:</b> {direction_text}
💵 <b>Текущая цена:</b> ${current_price:.6f}
🎯 <b>Уровень пробоя:</b> ${breakout.get('level', 0):.6f}

📈 <b>Сила уровня:</b> {breakout.get('strength', 0):.1f}/10
📊 <b>Объем подтверждения:</b> {breakout.get('volume_confirmation', 0):.1f}x

🔍 <b>Стратегия:</b> Пробой важных уровней
⏰ <b>Время:</b> {datetime.now().strftime('%H:%M:%S')}

🚨 <b>Рекомендация:</b> Проверьте стакан и откройте позицию!
"""
            
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=ParseMode.HTML
            )
            
            logging.info(f"✅ Отправлен алерт пробоя для {symbol}")
            return True
            
        except Exception as e:
            logging.error(f"❌ Ошибка отправки алерта пробоя: {e}")
            return False
    
    async def send_false_breakout_alert(self, signal_data: Dict[str, Any]):
        """Отправка алерта о ложном выносе"""
        if not self.bot or not self.chat_id:
            return False
        
        try:
            false_breakout = signal_data.get('false_breakout_signal', {})
            symbol = signal_data.get('symbol', 'Unknown')
            current_price = signal_data.get('current_price', 0)
            
            direction_emoji = "🟢" if false_breakout.get('direction') == 'long' else "🔴"
            direction_text = "LONG 📈" if false_breakout.get('direction') == 'long' else "SHORT 📉"
            fake_type = "ЛОЖНЫЙ ПРОБОЙ ВВЕРХ" if false_breakout.get('type') == 'false_breakout_up' else "ЛОЖНЫЙ ПРОБОЙ ВНИЗ"
            
            message = f"""
{direction_emoji} <b>СИГНАЛ: {fake_type}</b>

💰 <b>Пара:</b> {symbol}
📊 <b>Направление:</b> {direction_text}
💵 <b>Текущая цена:</b> ${current_price:.6f}
🎯 <b>Уровень возврата:</b> ${false_breakout.get('return_level', 0):.6f}

⚡ <b>Сила сигнала:</b> {false_breakout.get('strength', 0):.1f}/10
🎯 <b>Тип:</b> Ложный вынос участников на стопах

🔍 <b>Стратегия:</b> Ложные выносы
⏰ <b>Время:</b> {datetime.now().strftime('%H:%M:%S')}

🚨 <b>Рекомендация:</b> Отличная точка входа против толпы!
"""
            
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=ParseMode.HTML
            )
            
            logging.info(f"✅ Отправлен алерт ложного выноса для {symbol}")
            return True
            
        except Exception as e:
            logging.error(f"❌ Ошибка отправки алерта ложного выноса: {e}")
            return False
    
    async def send_impulse_alert(self, signal_data: Dict[str, Any]):
        """Отправка алерта об импульсе"""
        if not self.bot or not self.chat_id:
            return False
        
        try:
            impulse = signal_data.get('impulse_signal', {})
            symbol = signal_data.get('symbol', 'Unknown')
            current_price = signal_data.get('current_price', 0)
            
            direction_emoji = "🟢" if impulse.get('direction') == 'long' else "🔴"
            direction_text = "LONG 📈" if impulse.get('direction') == 'long' else "SHORT 📉"
            impulse_type = "ИМПУЛЬС ВВЕРХ" if impulse.get('type') == 'impulse_up' else "ИМПУЛЬС ВНИЗ"
            
            message = f"""
⚡ <b>СИГНАЛ: {impulse_type}</b>

💰 <b>Пара:</b> {symbol}
📊 <b>Направление:</b> {direction_text}
💵 <b>Текущая цена:</b> ${current_price:.6f}

📈 <b>Движение цены:</b> {impulse.get('price_move', 0)*100:.2f}%
📊 <b>Множитель объема:</b> {impulse.get('volume_factor', 0):.1f}x
⚡ <b>Сила импульса:</b> {impulse.get('strength', 0):.2f}

🔍 <b>Стратегия:</b> Импульсные движения
⏰ <b>Время:</b> {datetime.now().strftime('%H:%M:%S')}

🚨 <b>Рекомендация:</b> Быстрый вход в начале тренда!
"""
            
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=ParseMode.HTML
            )
            
            logging.info(f"✅ Отправлен алерт импульса для {symbol}")
            return True
            
        except Exception as e:
            logging.error(f"❌ Ошибка отправки алерта импульса: {e}")
            return False
    
    async def send_market_overview(self, active_pairs: list, total_signals: int):
        """Отправка обзора рынка"""
        if not self.bot or not self.chat_id:
            return False
        
        try:
            pairs_text = "\n".join([f"• {pair}" for pair in active_pairs[:10]])
            
            message = f"""
📊 <b>ОБЗОР РЫНКА - ФЬЮЧЕРСЫ BINANCE</b>

🎯 <b>Активных пар:</b> {len(active_pairs)}
🚨 <b>Сигналов за сессию:</b> {total_signals}

💰 <b>Отслеживаемые пары (ТОП-10):</b>
{pairs_text}

📈 <b>Критерии отбора:</b>
• Суточный оборот: 300М$+
• Активные уровни поддержки/сопротивления  
• Анализ ложных выносов
• Импульсные движения

⏰ <b>Время обновления:</b> {datetime.now().strftime('%H:%M:%S')}

🤖 <b>Статус:</b> Активное сканирование...
"""
            
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=ParseMode.HTML
            )
            
            logging.info("✅ Отправлен обзор рынка")
            return True
            
        except Exception as e:
            logging.error(f"❌ Ошибка отправки обзора рынка: {e}")
            return False
    

    async def send_trend_volume_alert(self, signal_data: Dict[str, Any]):
        """Send Trend + Volume expansion setup alert."""
        if not self.bot or not self.chat_id:
            return False

        signal = (signal_data or {}).get("entry_signal") or {}
        if not signal or not signal.get("direction"):
            return False

        try:
            direction = signal.get("direction", "").upper()
            emoji = "🚀" if direction == "LONG" else "📉"
            symbol = signal_data.get("symbol", "Unknown")
            price = signal.get("entry_price") or signal_data.get("current_price")
            volume_context = signal_data.get("volume_context", {}) or {}
            trend_context = signal_data.get("trend_context", {}) or {}
            price_action = signal_data.get("price_action", {}) or {}
            filters = signal_data.get("filters", {}) or {}
            risk_context = signal_data.get("risk_context", {}) or {}

            spike_percent = volume_context.get("spike_percent")
            obv_slope = volume_context.get("obv_slope")
            delta_ratio = volume_context.get("delta_ratio")
            confidence = trend_context.get("confidence")
            breakout_level = price_action.get("breakout_level")
            pattern = price_action.get("pattern") or "-"
            trail = signal.get("trail")
            stop = signal.get("stop")
            target = signal.get("target")
            rr = risk_context.get("reward_to_risk")
            funding_rate = filters.get("funding_rate")
            rsi_value = filters.get("rsi_value")

            def fmt(value, digits=4, default="-"):
                if value is None:
                    return default
                try:
                    return f"{float(value):.{digits}f}"
                except (TypeError, ValueError):
                    return default

            price_text = f"${fmt(price, 4)}" if price is not None else "-"
            spike_text = f"+{float(spike_percent):.1f}%" if isinstance(spike_percent, (int, float)) else "-"
            obv_text = fmt(obv_slope, 3)
            delta_text = f"{float(delta_ratio) * 100:.1f}%" if isinstance(delta_ratio, (int, float)) else "-"
            confidence_text = f"{float(confidence) * 100:.0f}%" if isinstance(confidence, (int, float)) else "-"
            breakout_text = fmt(breakout_level, 4)
            trail_text = fmt(trail, 4)
            stop_text = fmt(stop, 4)
            target_text = fmt(target, 4)
            rr_text = fmt(rr, 2)
            funding_text = f"{float(funding_rate) * 100:.3f}%" if isinstance(funding_rate, (int, float)) else "-"
            rsi_text = fmt(rsi_value, 1)

            rsi_flag = "OK" if filters.get("rsi_ok", True) else "CHK"
            funding_flag = "OK" if filters.get("funding_ok", True) else "CHK"
            delta_flag = "OK" if filters.get("delta_ok", True) else "CHK"

            tf_entry = signal_data.get("entry_timeframe", "15m")
            tf_exec = signal_data.get("execution_timeframe", "5m")
            tv_symbol = symbol.replace('/', '')
            breakout_ok = "YES" if price_action.get("m15_breakout") else "NO"

            message = f"""
{emoji} <b>TREND + VOLUME SETUP</b>

<b>Symbol:</b> {symbol}
<b>Direction:</b> {direction or '-'}
<b>Price:</b> {price_text}
<b>Trend:</b> bias {trend_context.get('bias', '-')} | confidence {confidence_text}
<b>Volume spike:</b> {spike_text} | OBV slope {obv_text} | Δ {delta_text}
<b>M15 breakout:</b> {breakout_ok} @ {breakout_text}
<b>M5 pattern:</b> {pattern}
<b>Timeframes:</b> {tf_entry} ➝ {tf_exec}

<b>Risk plan:</b> stop {stop_text} | target {target_text} | R:R {rr_text} | trail EMA {trail_text}
<b>Filters:</b> RSI {rsi_flag} ({rsi_text}) · Funding {funding_flag} ({funding_text}) · Delta {delta_flag} ({delta_text})

<b>TradingView:</b> <a href="https://www.tradingview.com/chart/?symbol=BINANCE:{tv_symbol}">Open chart</a>
"""

            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True
            )
            logging.info(f"✅ Sent trend volume alert for {symbol}")
            return True
        except Exception as exc:
            logging.error(f"Failed to send trend volume alert: {exc}")
            return False


    async def send_error_alert(self, error_message: str, context: str = ""):
        """Отправка алерта об ошибке"""
        if not self.bot or not self.chat_id:
            return False
        
        try:
            message = f"""
❌ <b>ОШИБКА СИСТЕМЫ</b>

📝 <b>Сообщение:</b> {error_message}
🔍 <b>Контекст:</b> {context}
⏰ <b>Время:</b> {datetime.now().strftime('%H:%M:%S')}

🚨 <b>Требуется внимание!</b>
"""
            
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=ParseMode.HTML
            )
            
            return True
            
        except Exception as e:
            logging.error(f"❌ Ошибка отправки алерта об ошибке: {e}")
            return False
    
    async def send_startup_message(self):
        """Отправка сообщения о запуске бота"""
        if not self.bot or not self.chat_id:
            return False
        
        try:
            message = f"""
🚀 <b>CRYPTO FUTURES BOT - ЗАПУЩЕН</b>

📊 <b>Биржа:</b> Binance Futures
🎯 <b>Стратегии:</b>
• Пробои важных уровней (3+ касания)
• Ложные выносы на стопах
• Импульсные движения

💰 <b>Фильтр ликвидности:</b> 300М$+ за 24ч

⚡ <b>Алерты настроены для:</b>
• Long/Short сигналы
• Анализ уровней поддержки/сопротивления
• Подтверждение объемом

⏰ <b>Время запуска:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

🤖 <b>Статус:</b> Готов к работе!
"""
            
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=ParseMode.HTML
            )
            
            logging.info("✅ Отправлено сообщение о запуске")
            return True
            
        except Exception as e:
            logging.error(f"❌ Ошибка отправки сообщения о запуске: {e}")
            return False
    
    async def test_connection(self) -> bool:
        """Тестирование подключения к Telegram"""
        if not self.bot:
            return False
        
        try:
            await self.bot.get_me()
            logging.info("✅ Подключение к Telegram успешно")
            return True
        except Exception as e:
            logging.error(f"❌ Ошибка подключения к Telegram: {e}")
            return False