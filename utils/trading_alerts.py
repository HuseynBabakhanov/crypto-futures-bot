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