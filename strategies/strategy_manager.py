"""
Менеджер торговых стратегий
"""

import asyncio
import logging
from typing import List, Dict, Any
from abc import ABC, abstractmethod


class BaseStrategy(ABC):
    """Базовый класс для торговых стратегий"""
    
    def __init__(self, name: str, config: dict, exchange_manager):
        self.name = name
        self.config = config
        self.exchange_manager = exchange_manager
        self.enabled = config.get('enabled', False)
        self.pairs = config.get('pairs', ['BTC/USDT'])
        self.exchange = config.get('exchange', 'binance')
    
    @abstractmethod
    async def analyze(self, symbol: str) -> Dict[str, Any]:
        """Анализ рынка для конкретной пары"""
        pass
    
    @abstractmethod
    async def should_buy(self, symbol: str, data: dict) -> bool:
        """Определение сигнала на покупку"""
        pass
    
    @abstractmethod
    async def should_sell(self, symbol: str, data: dict) -> bool:
        """Определение сигнала на продажу"""
        pass
    
    async def execute(self, symbol: str):
        """Выполнение стратегии для символа"""
        if not self.enabled:
            return
        
        try:
            # Анализ данных
            data = await self.analyze(symbol)
            if not data:
                return
            
            # Проверка сигналов
            if await self.should_buy(symbol, data):
                await self._execute_buy(symbol, data)
            elif await self.should_sell(symbol, data):
                await self._execute_sell(symbol, data)
                
        except Exception as e:
            logging.error(f"Ошибка выполнения стратегии {self.name} для {symbol}: {e}")
    
    async def _execute_buy(self, symbol: str, data: dict):
        """Выполнение покупки"""
        amount = self.config.get('amount', 100)  # USDT
        
        # Получение текущей цены
        ticker = await self.exchange_manager.get_ticker(self.exchange, symbol)
        if not ticker:
            return
        
        price = ticker['last']
        quantity = amount / price
        
        logging.info(f"🟢 {self.name}: Сигнал на покупку {symbol} по цене {price}")
        
        # Размещение ордера (если торговля включена)
        if self.exchange_manager.config.is_trading_enabled():
            order = await self.exchange_manager.place_order(
                self.exchange, symbol, 'market', 'buy', quantity
            )
            if order:
                logging.info(f"✅ Покупка выполнена: {order['id']}")
    
    async def _execute_sell(self, symbol: str, data: dict):
        """Выполнение продажи"""
        # Получение баланса
        balance = await self.exchange_manager.get_balance(self.exchange)
        if not balance:
            return
        
        base_currency = symbol.split('/')[0]
        available = balance.get('free', {}).get(base_currency, 0)
        
        if available > 0:
            ticker = await self.exchange_manager.get_ticker(self.exchange, symbol)
            if not ticker:
                return
            
            price = ticker['last']
            logging.info(f"🔴 {self.name}: Сигнал на продажу {symbol} по цене {price}")
            
            # Размещение ордера (если торговля включена)
            if self.exchange_manager.config.is_trading_enabled():
                order = await self.exchange_manager.place_order(
                    self.exchange, symbol, 'market', 'sell', available
                )
                if order:
                    logging.info(f"✅ Продажа выполнена: {order['id']}")


class SimpleMovingAverageStrategy(BaseStrategy):
    """Стратегия на основе скользящих средних"""
    
    async def analyze(self, symbol: str) -> Dict[str, Any]:
        """Анализ с использованием скользящих средних"""
        # Получение исторических данных
        ohlcv = await self.exchange_manager.get_ohlcv(
            self.exchange, symbol, '1h', 50
        )
        
        if not ohlcv or len(ohlcv) < 50:
            return {}
        
        # Вычисление SMA
        closes = [candle[4] for candle in ohlcv]  # Цены закрытия
        sma_20 = sum(closes[-20:]) / 20
        sma_50 = sum(closes[-50:]) / 50
        current_price = closes[-1]
        
        return {
            'current_price': current_price,
            'sma_20': sma_20,
            'sma_50': sma_50,
            'trend': 'up' if sma_20 > sma_50 else 'down'
        }
    
    async def should_buy(self, symbol: str, data: dict) -> bool:
        """Покупка при пересечении SMA снизу вверх"""
        if not data:
            return False
        
        return (data['sma_20'] > data['sma_50'] and 
                data['current_price'] > data['sma_20'])
    
    async def should_sell(self, symbol: str, data: dict) -> bool:
        """Продажа при пересечении SMA сверху вниз"""
        if not data:
            return False
        
        return (data['sma_20'] < data['sma_50'] and 
                data['current_price'] < data['sma_20'])


class DCAStrategy(BaseStrategy):
    """Стратегия усреднения по стоимости (DCA)"""
    
    def __init__(self, name: str, config: dict, exchange_manager):
        super().__init__(name, config, exchange_manager)
        self.last_buy_time = {}
        self.buy_interval = config.get('buy_interval_hours', 24)  # Часы
    
    async def analyze(self, symbol: str) -> Dict[str, Any]:
        """Простой анализ для DCA"""
        ticker = await self.exchange_manager.get_ticker(self.exchange, symbol)
        if not ticker:
            return {}
        
        return {
            'current_price': ticker['last'],
            'timestamp': ticker['timestamp']
        }
    
    async def should_buy(self, symbol: str, data: dict) -> bool:
        """Покупка через определенные интервалы"""
        if not data:
            return False
        
        import time
        current_time = time.time() * 1000  # Миллисекунды
        last_buy = self.last_buy_time.get(symbol, 0)
        
        # Проверка интервала
        if current_time - last_buy >= self.buy_interval * 3600 * 1000:
            self.last_buy_time[symbol] = current_time
            return True
        
        return False
    
    async def should_sell(self, symbol: str, data: dict) -> bool:
        """DCA стратегия не продает автоматически"""
        return False


class StrategyManager:
    """Менеджер для управления торговыми стратегиями"""
    
    def __init__(self, config_manager, exchange_manager):
        self.config = config_manager
        self.exchange_manager = exchange_manager
        self.strategies = []
        self.initialize_strategies()
    
    def initialize_strategies(self):
        """Инициализация стратегий"""
        # Простая SMA стратегия
        sma_config = {
            'enabled': True,
            'pairs': self.config.get_trading_pairs(),
            'exchange': 'binance',
            'amount': self.config.get('trading.default_amount', 100)
        }
        
        self.strategies.append(
            SimpleMovingAverageStrategy('SMA_Strategy', sma_config, self.exchange_manager)
        )
        
        # DCA стратегия
        dca_config = {
            'enabled': False,  # По умолчанию отключена
            'pairs': ['BTC/USDT'],
            'exchange': 'binance',
            'amount': 50,
            'buy_interval_hours': 168  # Неделя
        }
        
        self.strategies.append(
            DCAStrategy('DCA_Strategy', dca_config, self.exchange_manager)
        )
        
        logging.info(f"✅ Инициализировано {len(self.strategies)} стратегий")
    
    async def execute_strategies(self):
        """Выполнение всех активных стратегий"""
        for strategy in self.strategies:
            if not strategy.enabled:
                continue
            
            for pair in strategy.pairs:
                try:
                    await strategy.execute(pair)
                except Exception as e:
                    logging.error(f"Ошибка выполнения стратегии {strategy.name} для {pair}: {e}")
            
            # Небольшая пауза между стратегиями
            await asyncio.sleep(0.1)
    
    def get_active_strategies(self) -> List[str]:
        """Получение списка активных стратегий"""
        return [s.name for s in self.strategies if s.enabled]
    
    def enable_strategy(self, strategy_name: str):
        """Включение стратегии"""
        for strategy in self.strategies:
            if strategy.name == strategy_name:
                strategy.enabled = True
                logging.info(f"✅ Стратегия {strategy_name} включена")
                return True
        return False
    
    def disable_strategy(self, strategy_name: str):
        """Отключение стратегии"""
        for strategy in self.strategies:
            if strategy.name == strategy_name:
                strategy.enabled = False
                logging.info(f"⛔ Стратегия {strategy_name} отключена")
                return True
        return False