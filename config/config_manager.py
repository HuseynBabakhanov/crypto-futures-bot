"""
Менеджер конфигурации для крипто бота
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional


class ConfigManager:
    def __init__(self, config_file: str = "config.json"):
        self.config_file = Path(config_file)
        self.config_data = {}
        self.load_config()
    
    def load_config(self):
        """Загрузка конфигурации из файла"""
        try:
            if self.config_file.exists():
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.config_data = json.load(f)
                logging.info(f"✅ Конфигурация загружена из {self.config_file}")
            else:
                logging.warning(f"⚠️ Файл конфигурации {self.config_file} не найден")
                self.config_data = {}
        except Exception as e:
            logging.error(f"❌ Ошибка загрузки конфигурации: {e}")
            self.config_data = {}
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Получение значения по ключу с поддержкой точечной нотации
        Например: get('exchanges.binance.api_key')
        """
        keys = key.split('.')
        value = self.config_data
        
        try:
            for k in keys:
                if isinstance(value, dict) and k in value:
                    value = value[k]
                else:
                    return default
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key: str, value: Any):
        """
        Установка значения по ключу с поддержкой точечной нотации
        """
        keys = key.split('.')
        data = self.config_data
        
        for k in keys[:-1]:
            if k not in data:
                data[k] = {}
            data = data[k]
        
        data[keys[-1]] = value
    
    def save_config(self):
        """Сохранение конфигурации в файл"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config_data, f, indent=2, ensure_ascii=False)
            logging.info(f"✅ Конфигурация сохранена в {self.config_file}")
        except Exception as e:
            logging.error(f"❌ Ошибка сохранения конфигурации: {e}")
    
    def is_exchange_enabled(self, exchange_name: str) -> bool:
        """Проверка, включена ли биржа"""
        return self.get(f'exchanges.{exchange_name}.enabled', False)
    
    def get_exchange_config(self, exchange_name: str) -> Dict[str, Any]:
        """Получение конфигурации биржи"""
        return self.get(f'exchanges.{exchange_name}', {})
    
    def get_trading_pairs(self) -> list:
        """Получение списка торговых пар"""
        return self.get('pairs', ['BTC/USDT'])
    
    def is_trading_enabled(self) -> bool:
        """Проверка, включена ли торговля"""
        return self.get('trading.enabled', False)
    
    def validate_config(self) -> tuple[bool, list]:
        """
        Валидация конфигурации
        Возвращает: (is_valid, errors)
        """
        errors = []
        
        # Проверка наличия базовых секций
        required_sections = ['exchanges', 'trading', 'pairs']
        for section in required_sections:
            if not self.get(section):
                errors.append(f"Отсутствует секция '{section}'")
        
        # Проверка настроек бирж
        exchanges = self.get('exchanges', {})
        for exchange_name, config in exchanges.items():
            if config.get('enabled'):
                if not config.get('api_key') or not config.get('secret'):
                    errors.append(f"Не настроены API ключи для {exchange_name}")
        
        # Проверка торговых пар
        pairs = self.get_trading_pairs()
        if not pairs:
            errors.append("Не указаны торговые пары")
        
        return len(errors) == 0, errors