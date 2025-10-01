"""
Менеджер для работы с биржами
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
import ccxt.async_support as ccxt


class ExchangeManager:
    def __init__(self, config_manager):
        self.config = config_manager
        self.exchanges = {}
        self.initialize_exchanges()
    
    def initialize_exchanges(self):
        """Инициализация подключений к биржам"""
        exchanges_config = self.config.get('exchanges', {})
        
        for exchange_name, config in exchanges_config.items():
            if config.get('enabled', False):
                try:
                    self.exchanges[exchange_name] = self._create_exchange(exchange_name, config)
                    logging.info(f"✅ Биржа {exchange_name} инициализирована")
                except Exception as e:
                    logging.error(f"❌ Ошибка инициализации биржи {exchange_name}: {e}")
    
    def _create_exchange(self, exchange_name: str, config: dict):
        """Создание объекта биржи"""
        exchange_class = getattr(ccxt, exchange_name.lower())
        
        exchange_config = {
            'apiKey': config.get('api_key'),
            'secret': config.get('secret'),
            'sandbox': config.get('sandbox', True),
            'enableRateLimit': True,
        }
        
        # Дополнительные параметры для конкретных бирж
        if exchange_name.lower() == 'bybit':
            exchange_config['options'] = {'defaultType': 'spot'}
        
        return exchange_class(exchange_config)
    
    async def get_ticker(self, exchange_name: str, symbol: str) -> Optional[dict]:
        """Получение тикера для символа"""
        if exchange_name not in self.exchanges:
            logging.error(f"Биржа {exchange_name} не инициализирована")
            return None
        
        try:
            exchange = self.exchanges[exchange_name]
            ticker = await exchange.fetch_ticker(symbol)
            return ticker
        except Exception as e:
            logging.error(f"Ошибка получения тикера {symbol} с {exchange_name}: {e}")
            return None
    
    async def get_balance(self, exchange_name: str) -> Optional[dict]:
        """Получение баланса"""
        if exchange_name not in self.exchanges:
            logging.error(f"Биржа {exchange_name} не инициализирована")
            return None
        
        try:
            exchange = self.exchanges[exchange_name]
            balance = await exchange.fetch_balance()
            return balance
        except Exception as e:
            logging.error(f"Ошибка получения баланса с {exchange_name}: {e}")
            return None
    
    async def place_order(self, exchange_name: str, symbol: str, order_type: str, 
                         side: str, amount: float, price: Optional[float] = None) -> Optional[dict]:
        """Размещение ордера"""
        if not self.config.is_trading_enabled():
            logging.warning("Торговля отключена в конфигурации")
            return None
        
        if exchange_name not in self.exchanges:
            logging.error(f"Биржа {exchange_name} не инициализирована")
            return None
        
        try:
            exchange = self.exchanges[exchange_name]
            
            if order_type == 'market':
                order = await exchange.create_market_order(symbol, side, amount)
            elif order_type == 'limit':
                if price is None:
                    raise ValueError("Цена обязательна для лимитного ордера")
                order = await exchange.create_limit_order(symbol, side, amount, price)
            else:
                raise ValueError(f"Неподдерживаемый тип ордера: {order_type}")
            
            logging.info(f"✅ Ордер размещен на {exchange_name}: {order['id']}")
            return order
            
        except Exception as e:
            logging.error(f"❌ Ошибка размещения ордера на {exchange_name}: {e}")
            return None
    
    async def get_order_book(self, exchange_name: str, symbol: str, limit: int = 20) -> Optional[dict]:
        """Получение стакана ордеров"""
        if exchange_name not in self.exchanges:
            return None
        
        try:
            exchange = self.exchanges[exchange_name]
            order_book = await exchange.fetch_order_book(symbol, limit)
            return order_book
        except Exception as e:
            logging.error(f"Ошибка получения стакана {symbol} с {exchange_name}: {e}")
            return None
    
    async def get_ohlcv(self, exchange_name: str, symbol: str, timeframe: str = '1h', 
                       limit: int = 100) -> Optional[List]:
        """Получение OHLCV данных"""
        if exchange_name not in self.exchanges:
            return None
        
        try:
            exchange = self.exchanges[exchange_name]
            ohlcv = await exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            return ohlcv
        except Exception as e:
            logging.error(f"Ошибка получения OHLCV {symbol} с {exchange_name}: {e}")
            return None
    
    async def get_open_orders(self, exchange_name: str, symbol: Optional[str] = None) -> Optional[List]:
        """Получение открытых ордеров"""
        if exchange_name not in self.exchanges:
            return None
        
        try:
            exchange = self.exchanges[exchange_name]
            orders = await exchange.fetch_open_orders(symbol)
            return orders
        except Exception as e:
            logging.error(f"Ошибка получения открытых ордеров с {exchange_name}: {e}")
            return None
    
    async def cancel_order(self, exchange_name: str, order_id: str, symbol: str) -> bool:
        """Отмена ордера"""
        if exchange_name not in self.exchanges:
            return False
        
        try:
            exchange = self.exchanges[exchange_name]
            await exchange.cancel_order(order_id, symbol)
            logging.info(f"✅ Ордер {order_id} отменен на {exchange_name}")
            return True
        except Exception as e:
            logging.error(f"❌ Ошибка отмены ордера {order_id} на {exchange_name}: {e}")
            return False
    
    def get_available_exchanges(self) -> List[str]:
        """Получение списка доступных бирж"""
        return list(self.exchanges.keys())
    
    async def test_connection(self, exchange_name: str) -> bool:
        """Тестирование подключения к бирже"""
        if exchange_name not in self.exchanges:
            return False
        
        try:
            exchange = self.exchanges[exchange_name]
            await exchange.load_markets()
            logging.info(f"✅ Подключение к {exchange_name} успешно")
            return True
        except Exception as e:
            logging.error(f"❌ Ошибка подключения к {exchange_name}: {e}")
            return False
    
    async def close(self):
        """Закрытие всех подключений"""
        for exchange_name, exchange in self.exchanges.items():
            try:
                await exchange.close()
                logging.info(f"✅ Подключение к {exchange_name} закрыто")
            except Exception as e:
                logging.error(f"❌ Ошибка закрытия подключения к {exchange_name}: {e}")