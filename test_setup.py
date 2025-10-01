#!/usr/bin/env python3
"""
Скрипт для тестирования настроек перед запуском основного бота
"""

import asyncio
import json
import logging
from pathlib import Path

from config.config_manager import ConfigManager
from exchanges.binance_futures import BinanceFuturesManager
from utils.trading_alerts import TradingAlertsBot
from utils.logger import setup_colored_logging


async def test_configuration():
    """Тестирование конфигурации"""
    print("🔧 Тестирование конфигурации...")
    
    config_file = Path("config.json")
    if not config_file.exists():
        print("❌ Файл config.json не найден!")
        print("📄 Скопируйте config.example.json в config.json")
        return False
    
    try:
        config = ConfigManager()
        is_valid, errors = config.validate_config()
        
        if not is_valid:
            print("❌ Ошибки в конфигурации:")
            for error in errors:
                print(f"  • {error}")
            return False
        
        print("✅ Конфигурация корректна")
        return True
        
    except Exception as e:
        print(f"❌ Ошибка загрузки конфигурации: {e}")
        return False


async def test_telegram():
    """Тестирование Telegram бота"""
    print("\n📱 Тестирование Telegram бота...")
    
    try:
        config = ConfigManager()
        
        if not config.get('telegram.enabled'):
            print("⚠️ Telegram отключен в конфигурации")
            return False
        
        bot_token = config.get('telegram.bot_token')
        chat_id = config.get('telegram.chat_id')
        
        if not bot_token or not chat_id:
            print("❌ Не настроены bot_token или chat_id")
            return False
        
        alert_bot = TradingAlertsBot(config)
        
        if await alert_bot.test_connection():
            print("✅ Подключение к Telegram успешно")
            
            # Отправка тестового сообщения
            test_message = """
🧪 <b>ТЕСТ ПОДКЛЮЧЕНИЯ</b>

✅ Crypto Futures Bot готов к отправке алертов!

🎯 <b>Стратегии активны:</b>
• Пробои важных уровней
• Ложные выносы на стопах  
• Импульсные движения

📊 <b>Фильтр:</b> Только пары с оборотом 300М$+

🚀 <b>Готов к работе!</b>
"""
            
            await alert_bot.bot.send_message(
                chat_id=chat_id,
                text=test_message,
                parse_mode='HTML'
            )
            
            print("✅ Тестовое сообщение отправлено в Telegram")
            return True
        else:
            print("❌ Не удалось подключиться к Telegram")
            return False
            
    except Exception as e:
        print(f"❌ Ошибка тестирования Telegram: {e}")
        return False


async def test_binance():
    """Тестирование подключения к Binance"""
    print("\n📈 Тестирование подключения к Binance...")
    
    try:
        config = ConfigManager()
        
        if not config.get('exchanges.binance.enabled'):
            print("⚠️ Binance отключен в конфигурации")
            return False
        
        binance_manager = BinanceFuturesManager(config)
        
        if await binance_manager.test_connection():
            print("✅ Подключение к Binance Futures успешно")
            
            # Получение пар с высоким объемом
            high_volume_pairs = await binance_manager.get_high_volume_pairs()
            
            if high_volume_pairs:
                print(f"✅ Найдено {len(high_volume_pairs)} пар с высоким объемом")
                print("📊 ТОП-5 пар по объему:")
                
                for i, pair in enumerate(high_volume_pairs[:5], 1):
                    ticker = await binance_manager.get_ticker(pair)
                    if ticker:
                        volume = ticker.get('quoteVolume', 0)
                        price = ticker.get('last', 0)
                        print(f"  {i}. {pair}: ${volume:,.0f} (${price:.4f})")
            
            await binance_manager.close()
            return True
        else:
            print("❌ Не удалось подключиться к Binance")
            return False
            
    except Exception as e:
        print(f"❌ Ошибка тестирования Binance: {e}")
        return False


async def test_strategy():
    """Тестирование стратегии на реальных данных"""
    print("\n🎯 Тестирование стратегий...")
    
    try:
        config = ConfigManager()
        binance_manager = BinanceFuturesManager(config)
        
        if not await binance_manager.test_connection():
            print("❌ Нет подключения к Binance")
            return False
        
        # Импорт стратегий
        from strategies.futures_strategies import LevelBreakoutStrategy
        
        # Тест стратегии на BTC/USDT
        strategy_config = {
            'enabled': True,
            'min_volume_24h': 300_000_000,
            'level_touches_min': 3,
            'lookback_periods': 100
        }
        
        strategy = LevelBreakoutStrategy('Test', strategy_config, binance_manager)
        
        print("🔍 Анализ BTC/USDT...")
        analysis = await strategy.analyze('BTC/USDT')
        
        if analysis:
            print("✅ Анализ выполнен успешно")
            print(f"  💰 Текущая цена: ${analysis.get('current_price', 0):.2f}")
            print(f"  📊 Объем 24ч: ${analysis.get('volume_24h', 0):,.0f}")
            
            support_levels = analysis.get('support_levels', [])
            resistance_levels = analysis.get('resistance_levels', [])
            
            print(f"  🔻 Уровней поддержки: {len(support_levels)}")
            print(f"  🔺 Уровней сопротивления: {len(resistance_levels)}")
            
            breakout_signal = analysis.get('breakout_signal')
            if breakout_signal:
                print(f"  🚨 Сигнал пробоя: {breakout_signal['type']} - {breakout_signal['direction']}")
            else:
                print("  ⏸️ Сигналов пробоя нет")
        else:
            print("⚠️ Не удалось получить анализ")
        
        await binance_manager.close()
        return True
        
    except Exception as e:
        print(f"❌ Ошибка тестирования стратегий: {e}")
        return False


async def main():
    """Основная функция тестирования"""
    print("🧪 ТЕСТИРОВАНИЕ CRYPTO FUTURES BOT")
    print("=" * 50)
    
    # Настройка простого логирования
    logging.basicConfig(level=logging.WARNING)
    
    tests_passed = 0
    total_tests = 4
    
    # Тест конфигурации
    if await test_configuration():
        tests_passed += 1
    
    # Тест Telegram
    if await test_telegram():
        tests_passed += 1
    
    # Тест Binance
    if await test_binance():
        tests_passed += 1
    
    # Тест стратегии
    if await test_strategy():
        tests_passed += 1
    
    # Результаты
    print("\n" + "=" * 50)
    print(f"📊 РЕЗУЛЬТАТЫ ТЕСТИРОВАНИЯ: {tests_passed}/{total_tests}")
    
    if tests_passed == total_tests:
        print("🎉 ВСЕ ТЕСТЫ ПРОЙДЕНЫ!")
        print("🚀 Бот готов к запуску: python futures_bot.py")
    else:
        print("⚠️ Некоторые тесты не пройдены")
        print("🔧 Проверьте настройки и попробуйте снова")
    
    print("\n📋 Следующие шаги:")
    print("1. Если тесты пройдены - запустите: python futures_bot.py")
    print("2. Проверьте алерты в Telegram")
    print("3. При получении сигналов - анализируйте и торгуйте вручную")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Тестирование прервано")
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")