#!/usr/bin/env python3
"""
Specialized Crypto Futures Trading Bot for Binance
Focuses on level breakouts, false breakouts, and impulse trading
Only trades high-volume pairs (300M+ daily volume)
"""

import asyncio
import json
import logging
import signal
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List

from config.config_manager import ConfigManager
from exchanges.binance_futures import BinanceFuturesManager
from strategies.futures_strategies import (
    LevelBreakoutStrategy,
    FalseBreakoutStrategy,
    ImpulseStrategy,
    TrendVolumeExpansionStrategy
)
from utils.logger import setup_colored_logging
from utils.trading_alerts import TradingAlertsBot


class CryptoFuturesBot:
    def __init__(self):
        self.config = None
        self.binance_manager = None
        self.alert_bot = None
        self.strategies = []
        self.running = False
        self.scan_interval = 30  # Секунды между сканированиями
        self.signals_count = 0
        self.last_market_overview = None
        
    async def initialize(self):
        """Инициализация бота"""
        try:
            # Загрузка конфигурации
            self.config = ConfigManager()
            
            # Проверка конфигурации
            is_valid, errors = self.config.validate_config()
            if not is_valid:
                logging.error("❌ Ошибки в конфигурации:")
                for error in errors:
                    logging.error(f"  • {error}")
                return False
            
            # Настройка логирования
            setup_colored_logging(self.config.get('logging'))
            logging.info("🚀 Запуск Crypto Futures Bot...")
            
            # Инициализация Binance Futures
            self.binance_manager = BinanceFuturesManager(self.config)
            
            # Тестирование подключения к бирже
            if not await self.binance_manager.test_connection():
                logging.error("❌ Не удалось подключиться к Binance Futures")
                return False
            
            # Инициализация Telegram алертов
            if self.config.get('telegram.enabled'):
                self.alert_bot = TradingAlertsBot(self.config)
                if await self.alert_bot.test_connection():
                    await self.alert_bot.send_startup_message()
                else:
                    logging.warning("⚠️ Telegram бот недоступен")
            
            # Инициализация стратегий
            await self.initialize_strategies()
            
            # Получение активных пар
            active_pairs = await self.binance_manager.get_high_volume_pairs()
            logging.info(f"✅ Найдено {len(active_pairs)} активных пар")
            
            logging.info("✅ Crypto Futures Bot готов к работе!")
            return True
            
        except Exception as e:
            logging.error(f"❌ Ошибка инициализации: {e}")
            return False
    
    async def initialize_strategies(self):
        """Инициализация торговых стратегий"""
        try:
            # Стратегия пробоев уровней
            breakout_config = {
                'enabled': True,
                'min_volume_24h': 300_000_000,
                'level_touches_min': 3,
                'lookback_periods': 100,
                'level_tolerance': 0.002
            }
            
            self.strategies.append(
                LevelBreakoutStrategy('LevelBreakout', breakout_config, self.binance_manager)
            )
            
            # Стратегия ложных выносов
            false_breakout_config = {
                'enabled': True,
                'min_volume_24h': 300_000_000,
                'false_breakout_threshold': 0.005,
                'return_time_limit': 5
            }
            
            self.strategies.append(
                FalseBreakoutStrategy('FalseBreakout', false_breakout_config, self.binance_manager)
            )
            
            # Стратегия импульсов
            impulse_config = {
                'enabled': True,
                'min_volume_24h': 300_000_000,
                'impulse_threshold': 0.015,
                'volume_multiplier': 2.0
            }
            
            self.strategies.append(
                ImpulseStrategy('Impulse', impulse_config, self.binance_manager)
            )

            trend_volume_config = self.config.get('strategies.trend_volume', {
                'enabled': True,
            }) or {'enabled': True}

            self.strategies.append(
                TrendVolumeExpansionStrategy('TrendVolumeExpansion', trend_volume_config, self.binance_manager)
            )
            
            logging.info(f"✅ Инициализировано {len(self.strategies)} стратегий")
            
        except Exception as e:
            logging.error(f"❌ Ошибка инициализации стратегий: {e}")
    
    async def start(self):
        """Запуск основного цикла бота"""
        if not await self.initialize():
            return
        
        self.running = True
        logging.info("🔄 Начинаем сканирование рынка фьючерсов...")
        
        try:
            # Отправка обзора рынка каждые 30 минут
            last_overview_time = datetime.now() - timedelta(minutes=30)
            
            while self.running:
                start_time = datetime.now()
                
                # Сканирование рынка
                await self.scan_market()
                
                # Отправка обзора рынка
                if datetime.now() - last_overview_time >= timedelta(minutes=30):
                    await self.send_market_overview()
                    last_overview_time = datetime.now()
                
                # Расчет времени выполнения и паузы
                execution_time = (datetime.now() - start_time).total_seconds()
                sleep_time = max(0, self.scan_interval - execution_time)
                
                logging.info(f"⏱️ Сканирование завершено за {execution_time:.1f}с, пауза {sleep_time:.1f}с")
                
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
                
        except KeyboardInterrupt:
            logging.info("⛔ Получен сигнал остановки")
        except Exception as e:
            logging.error(f"❌ Ошибка в основном цикле: {e}")
            if self.alert_bot:
                await self.alert_bot.send_error_alert(str(e), "Основной цикл")
        finally:
            await self.shutdown()
    
    async def scan_market(self):
        """Сканирование рынка на предмет сигналов"""
        try:
            # Получение активных пар
            active_pairs = self.binance_manager.active_pairs
            if not active_pairs:
                active_pairs = await self.binance_manager.get_high_volume_pairs()
            
            # Ограничиваем сканирование ТОП-20 парами для быстроты
            pairs_to_scan = active_pairs[:20]
            
            logging.info(f"🔍 Сканируем {len(pairs_to_scan)} пар...")
            
            # Сканирование каждой пары всеми стратегиями
            for symbol in pairs_to_scan:
                try:
                    await self.analyze_symbol(symbol)
                    
                    # Небольшая пауза между парами
                    await asyncio.sleep(0.1)
                    
                except Exception as e:
                    logging.error(f"Ошибка анализа {symbol}: {e}")
            
            logging.info(f"✅ Сканирование завершено. Сигналов за сессию: {self.signals_count}")
            
        except Exception as e:
            logging.error(f"❌ Ошибка сканирования рынка: {e}")
    
    async def analyze_symbol(self, symbol: str):
        """Анализ конкретной пары всеми стратегиями"""
        try:
            for strategy in self.strategies:
                if not strategy.enabled:
                    continue
                
                # Анализ стратегией
                analysis = await strategy.analyze(symbol)
                if not analysis:
                    continue
                
                # Проверка сигналов
                signal_detected = False
                
                # Проверка long сигнала
                if await strategy.should_buy(symbol, analysis):
                    await self.handle_signal(strategy.name, 'LONG', symbol, analysis)
                    signal_detected = True
                
                # Проверка short сигнала
                if await strategy.should_sell(symbol, analysis):
                    await self.handle_signal(strategy.name, 'SHORT', symbol, analysis)
                    signal_detected = True
                
                if signal_detected:
                    self.signals_count += 1
                
        except Exception as e:
            logging.error(f"Ошибка анализа символа {symbol}: {e}")
    
    async def handle_signal(self, strategy_name: str, direction: str, symbol: str, analysis: Dict):
        """Обработка торгового сигнала"""
        try:
            logging.info(f"🚨 СИГНАЛ: {strategy_name} - {direction} {symbol}")
            
            # Отправка алерта в Telegram
            if self.alert_bot:
                if strategy_name == 'LevelBreakout':
                    await self.alert_bot.send_level_breakout_alert(analysis)
                elif strategy_name == 'FalseBreakout':
                    await self.alert_bot.send_false_breakout_alert(analysis)
                elif strategy_name == 'Impulse':
                    await self.alert_bot.send_impulse_alert(analysis)
                elif strategy_name == 'TrendVolumeExpansion':
                    await self.alert_bot.send_trend_volume_alert(analysis)
            
            # Логирование подробностей сигнала
            current_price = analysis.get('current_price', 0)
            volume_24h = analysis.get('volume_24h', 0)
            
            logging.info(f"  💰 Цена: ${current_price:.6f}")
            logging.info(f"  📊 Объем 24ч: ${volume_24h:,.0f}")
            logging.info(f"  ⏰ Время: {datetime.now().strftime('%H:%M:%S')}")
            
        except Exception as e:
            logging.error(f"❌ Ошибка обработки сигнала: {e}")
    
    async def send_market_overview(self):
        """Отправка обзора рынка"""
        try:
            if self.alert_bot and self.binance_manager.active_pairs:
                await self.alert_bot.send_market_overview(
                    self.binance_manager.active_pairs,
                    self.signals_count
                )
        except Exception as e:
            logging.error(f"❌ Ошибка отправки обзора рынка: {e}")
    
    async def shutdown(self):
        """Корректное завершение работы"""
        logging.info("🛑 Завершение работы бота...")
        self.running = False
        
        # Закрытие подключений
        if self.binance_manager:
            await self.binance_manager.close()
        
        logging.info("👋 Crypto Futures Bot остановлен")


def signal_handler(signum, frame):
    """Обработчик сигналов"""
    logging.info(f"Получен сигнал {signum}")
    sys.exit(0)


async def main():
    """Главная функция"""
    # Регистрация обработчиков сигналов
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Создание и запуск бота
    bot = CryptoFuturesBot()
    await bot.start()


if __name__ == "__main__":
    # Проверка файла конфигурации
    config_path = Path("config.json")
    if not config_path.exists():
        print("❌ Файл config.json не найден!")
        print("📄 Скопируйте config.example.json в config.json и заполните настройки")
        print("\n🔧 Минимальные настройки для Telegram алертов:")
        print("  1. Создайте бота через @BotFather")
        print("  2. Получите токен бота")
        print("  3. Получите ваш chat_id через @userinfobot")
        print("  4. Заполните telegram.bot_token и telegram.chat_id")
        print("  5. Установите telegram.enabled: true")
        sys.exit(1)
    
    # Запуск бота
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 До свидания!")
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
        sys.exit(1)