#!/usr/bin/env python3
"""
Crypto Trading Bot - Главный файл запуска
"""

import asyncio
import json
import logging
import signal
import sys
from pathlib import Path

from config.config_manager import ConfigManager
from exchanges.exchange_manager import ExchangeManager
from strategies.strategy_manager import StrategyManager
from utils.logger import setup_logging
from utils.telegram_bot import TelegramBot


class CryptoBot:
    def __init__(self):
        self.config = None
        self.exchange_manager = None
        self.strategy_manager = None
        self.telegram_bot = None
        self.running = False
        
    async def initialize(self):
        """Инициализация бота"""
        try:
            # Загрузка конфигурации
            self.config = ConfigManager()
            
            # Настройка логирования
            setup_logging(self.config.get('logging'))
            logging.info("🚀 Запуск Crypto Bot...")
            
            # Инициализация компонентов
            self.exchange_manager = ExchangeManager(self.config)
            self.strategy_manager = StrategyManager(self.config, self.exchange_manager)
            
            # Telegram бот (опционально)
            if self.config.get('telegram.enabled'):
                self.telegram_bot = TelegramBot(self.config)
                await self.telegram_bot.start()
            
            logging.info("✅ Crypto Bot успешно инициализирован")
            return True
            
        except Exception as e:
            logging.error(f"❌ Ошибка инициализации: {e}")
            return False
    
    async def start(self):
        """Запуск основного цикла бота"""
        if not await self.initialize():
            return
        
        self.running = True
        logging.info("🔄 Начинаем основной цикл торговли...")
        
        try:
            while self.running:
                await self.strategy_manager.execute_strategies()
                await asyncio.sleep(1)  # Пауза между циклами
                
        except KeyboardInterrupt:
            logging.info("⛔ Получен сигнал остановки")
        except Exception as e:
            logging.error(f"❌ Ошибка в основном цикле: {e}")
        finally:
            await self.shutdown()
    
    async def shutdown(self):
        """Корректное завершение работы"""
        logging.info("🛑 Завершение работы бота...")
        self.running = False
        
        if self.telegram_bot:
            await self.telegram_bot.stop()
        
        if self.exchange_manager:
            await self.exchange_manager.close()
        
        logging.info("👋 Crypto Bot остановлен")

def signal_handler(signum, frame):
    """Обработчик сигналов для корректного завершения"""
    logging.info(f"Получен сигнал {signum}")
    sys.exit(0)

async def main():
    """Главная функция"""
    # Регистрация обработчиков сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Создание и запуск бота
    bot = CryptoBot()
    await bot.start()

if __name__ == "__main__":
    # Проверка существования файла конфигурации
    config_path = Path("config.json")
    if not config_path.exists():
        print("❌ Файл config.json не найден!")
        print("📄 Скопируйте config.example.json в config.json и заполните настройки")
        sys.exit(1)
    
    # Запуск бота
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 До свидания!")
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
        sys.exit(1)