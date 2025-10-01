"""
Telegram бот для уведомлений и управления
"""

import asyncio
import logging
from typing import Optional, Dict, Any
from telegram import Bot, Update
from telegram.ext import Application, CommandHandler, ContextTypes


class TelegramBot:
    def __init__(self, config_manager):
        self.config = config_manager
        self.bot_token = self.config.get('telegram.bot_token')
        self.chat_id = self.config.get('telegram.chat_id')
        self.application = None
        self.bot = None
        
        if self.bot_token:
            self.setup_bot()
    
    def setup_bot(self):
        """Настройка Telegram бота"""
        try:
            self.application = Application.builder().token(self.bot_token).build()
            self.bot = Bot(token=self.bot_token)
            
            # Регистрация команд
            self.application.add_handler(CommandHandler("start", self.start_command))
            self.application.add_handler(CommandHandler("status", self.status_command))
            self.application.add_handler(CommandHandler("balance", self.balance_command))
            self.application.add_handler(CommandHandler("help", self.help_command))
            
            logging.info("✅ Telegram бот настроен")
            
        except Exception as e:
            logging.error(f"❌ Ошибка настройки Telegram бота: {e}")
    
    async def start(self):
        """Запуск Telegram бота"""
        if self.application:
            try:
                await self.application.initialize()
                await self.application.start()
                logging.info("🤖 Telegram бот запущен")
                
                # Отправка приветственного сообщения
                await self.send_message("🚀 Crypto Bot запущен!")
                
            except Exception as e:
                logging.error(f"❌ Ошибка запуска Telegram бота: {e}")
    
    async def stop(self):
        """Остановка Telegram бота"""
        if self.application:
            try:
                await self.send_message("🛑 Crypto Bot остановлен")
                await self.application.stop()
                await self.application.shutdown()
                logging.info("🤖 Telegram бот остановлен")
            except Exception as e:
                logging.error(f"❌ Ошибка остановки Telegram бота: {e}")
    
    async def send_message(self, text: str, parse_mode: str = 'HTML') -> bool:
        """Отправка сообщения в Telegram"""
        if not self.bot or not self.chat_id:
            return False
        
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=text,
                parse_mode=parse_mode
            )
            return True
        except Exception as e:
            logging.error(f"❌ Ошибка отправки сообщения в Telegram: {e}")
            return False
    
    async def send_trade_alert(self, exchange: str, symbol: str, side: str, 
                              price: float, amount: float, order_id: str = None):
        """Отправка уведомления о сделке"""
        emoji = "🟢" if side.lower() == "buy" else "🔴"
        side_ru = "Покупка" if side.lower() == "buy" else "Продажа"
        
        message = f"""
{emoji} <b>{side_ru}</b>
    
📊 <b>Биржа:</b> {exchange.upper()}
💰 <b>Пара:</b> {symbol}
💵 <b>Цена:</b> ${price:.8f}
📦 <b>Количество:</b> {amount:.8f}
"""
        
        if order_id:
            message += f"🆔 <b>ID ордера:</b> {order_id}"
        
        await self.send_message(message)
    
    async def send_price_alert(self, symbol: str, current_price: float, 
                              change_percent: float, timeframe: str = "24h"):
        """Отправка уведомления о цене"""
        emoji = "📈" if change_percent > 0 else "📉"
        sign = "+" if change_percent > 0 else ""
        
        message = f"""
{emoji} <b>Изменение цены</b>

💰 <b>Пара:</b> {symbol}
💵 <b>Цена:</b> ${current_price:.8f}
📊 <b>Изменение ({timeframe}):</b> {sign}{change_percent:.2f}%
"""
        
        await self.send_message(message)
    
    async def send_error_alert(self, error_message: str, context: str = ""):
        """Отправка уведомления об ошибке"""
        message = f"""
❌ <b>Ошибка</b>

📝 <b>Сообщение:</b> {error_message}
"""
        
        if context:
            message += f"🔍 <b>Контекст:</b> {context}"
        
        await self.send_message(message)
    
    # Команды бота
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /start"""
        welcome_message = """
🤖 <b>Crypto Bot</b>

Добро пожаловать! Этот бот поможет вам отслеживать торговлю.

<b>Доступные команды:</b>
/status - Статус бота
/balance - Баланс на биржах
/help - Помощь
"""
        await update.message.reply_text(welcome_message, parse_mode='HTML')
    
    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /status"""
        # Здесь можно добавить логику получения статуса
        status_message = """
📊 <b>Статус бота</b>

🟢 <b>Статус:</b> Активен
⏰ <b>Время работы:</b> 2ч 30м
🔄 <b>Стратегии:</b> 2 активных
💹 <b>Сделки сегодня:</b> 5
"""
        await update.message.reply_text(status_message, parse_mode='HTML')
    
    async def balance_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /balance"""
        # Здесь можно добавить логику получения баланса
        balance_message = """
💰 <b>Баланс на биржах</b>

<b>Binance:</b>
• USDT: 1,250.00
• BTC: 0.05432
• ETH: 2.1234

<b>Общая стоимость:</b> ~$3,450.00
"""
        await update.message.reply_text(balance_message, parse_mode='HTML')
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Команда /help"""
        help_message = """
🆘 <b>Помощь</b>

<b>Команды:</b>
/start - Запуск бота
/status - Статус работы
/balance - Баланс на биржах
/help - Эта справка

<b>Уведомления:</b>
• 🟢 Покупки
• 🔴 Продажи
• 📈 Изменения цен
• ❌ Ошибки

<b>Настройка:</b>
Настройте токен бота и chat_id в config.json
"""
        await update.message.reply_text(help_message, parse_mode='HTML')


# Функция для быстрой отправки уведомлений
async def send_telegram_notification(config_manager, message: str):
    """Быстрая отправка уведомления в Telegram"""
    if not config_manager.get('telegram.enabled'):
        return False
    
    bot_token = config_manager.get('telegram.bot_token')
    chat_id = config_manager.get('telegram.chat_id')
    
    if not bot_token or not chat_id:
        return False
    
    try:
        bot = Bot(token=bot_token)
        await bot.send_message(chat_id=chat_id, text=message, parse_mode='HTML')
        return True
    except Exception as e:
        logging.error(f"❌ Ошибка отправки уведомления: {e}")
        return False