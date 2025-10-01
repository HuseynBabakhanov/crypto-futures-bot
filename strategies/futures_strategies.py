"""
Специализированные стратегии для фьючерсной торговли на Binance
Фокус на пробои уровней, ложные выносы, анализ ликвидности
"""

import asyncio
import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import ta

from strategies.strategy_manager import BaseStrategy


class LevelBreakoutStrategy(BaseStrategy):
    """
    Стратегия на пробои важных уровней
    - Поиск уровней с 3+ касаниями
    - Анализ поджимки к уровню
    - Определение силы пробоя
    """
    
    def __init__(self, name: str, config: dict, exchange_manager):
        super().__init__(name, config, exchange_manager)
        self.min_volume_24h = config.get('min_volume_24h', 300_000_000)  # 300млн$
        self.level_touches_min = config.get('level_touches_min', 3)
        self.lookback_periods = config.get('lookback_periods', 100)
        self.level_tolerance = config.get('level_tolerance', 0.002)  # 0.2%
        
    async def analyze(self, symbol: str) -> Dict:
        """Анализ для поиска пробоев уровней"""
        try:
            # Проверка объема торгов
            ticker = await self.exchange_manager.get_ticker(symbol)
            if not ticker or not self._check_volume_requirement(ticker):
                return {}
            
            # Получение исторических данных
            ohlcv = await self.exchange_manager.get_ohlcv(symbol, '1h', self.lookback_periods)
            
            if not ohlcv or len(ohlcv) < self.lookback_periods:
                return {}
            
            df = self._prepare_dataframe(ohlcv)
            
            # Поиск уровней поддержки/сопротивления
            support_levels = self._find_support_levels(df)
            resistance_levels = self._find_resistance_levels(df)
            
            # Анализ текущей ситуации
            current_price = df['close'].iloc[-1]
            analysis = {
                'symbol': symbol,
                'current_price': current_price,
                'volume_24h': ticker.get('quoteVolume', 0),
                'support_levels': support_levels,
                'resistance_levels': resistance_levels,
                'is_squeezing': self._detect_squeeze(df),
                'breakout_signal': None,
                'timestamp': datetime.now()
            }
            
            # Определение сигнала пробоя
            breakout_signal = self._detect_breakout(df, support_levels, resistance_levels)
            if breakout_signal:
                analysis['breakout_signal'] = breakout_signal
                logging.info(f"🚨 {symbol}: Обнаружен сигнал пробоя - {breakout_signal}")
            
            return analysis
            
        except Exception as e:
            logging.error(f"Ошибка анализа {symbol}: {e}")
            return {}
    
    def _check_volume_requirement(self, ticker: dict) -> bool:
        """Проверка требования по объему торгов"""
        volume_24h = ticker.get('quoteVolume', 0)
        return float(volume_24h) >= self.min_volume_24h
    
    def _prepare_dataframe(self, ohlcv: List) -> pd.DataFrame:
        """Подготовка DataFrame из OHLCV данных"""
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        
        # Добавление технических индикаторов
        df['ema_20'] = ta.trend.ema_indicator(df['close'], window=20)
        df['ema_50'] = ta.trend.ema_indicator(df['close'], window=50)
        df['rsi'] = ta.momentum.rsi(df['close'], window=14)
        df['atr'] = ta.volatility.average_true_range(df['high'], df['low'], df['close'], window=14)
        
        return df
    
    def _find_support_levels(self, df: pd.DataFrame) -> List[Dict]:
        """Поиск уровней поддержки с множественными касаниями"""
        lows = df['low'].values
        levels = []
        
        # Поиск локальных минимумов
        for i in range(2, len(lows) - 2):
            if (lows[i] < lows[i-1] and lows[i] < lows[i+1] and 
                lows[i] < lows[i-2] and lows[i] < lows[i+2]):
                
                level_price = lows[i]
                touches = self._count_level_touches(df, level_price, 'support')
                
                if touches >= self.level_touches_min:
                    levels.append({
                        'price': level_price,
                        'touches': touches,
                        'index': i,
                        'strength': self._calculate_level_strength(df, level_price, 'support')
                    })
        
        # Сортировка по силе уровня
        return sorted(levels, key=lambda x: x['strength'], reverse=True)[:5]
    
    def _find_resistance_levels(self, df: pd.DataFrame) -> List[Dict]:
        """Поиск уровней сопротивления с множественными касаниями"""
        highs = df['high'].values
        levels = []
        
        # Поиск локальных максимумов
        for i in range(2, len(highs) - 2):
            if (highs[i] > highs[i-1] and highs[i] > highs[i+1] and 
                highs[i] > highs[i-2] and highs[i] > highs[i+2]):
                
                level_price = highs[i]
                touches = self._count_level_touches(df, level_price, 'resistance')
                
                if touches >= self.level_touches_min:
                    levels.append({
                        'price': level_price,
                        'touches': touches,
                        'index': i,
                        'strength': self._calculate_level_strength(df, level_price, 'resistance')
                    })
        
        # Сортировка по силе уровня
        return sorted(levels, key=lambda x: x['strength'], reverse=True)[:5]
    
    def _count_level_touches(self, df: pd.DataFrame, level: float, level_type: str) -> int:
        """Подсчет касаний уровня"""
        tolerance = level * self.level_tolerance
        touches = 0
        
        if level_type == 'support':
            for low in df['low']:
                if abs(low - level) <= tolerance:
                    touches += 1
        else:  # resistance
            for high in df['high']:
                if abs(high - level) <= tolerance:
                    touches += 1
        
        return touches
    
    def _calculate_level_strength(self, df: pd.DataFrame, level: float, level_type: str) -> float:
        """Расчет силы уровня"""
        touches = self._count_level_touches(df, level, level_type)
        
        # Факторы силы: количество касаний, объем на уровне, время формирования
        volume_factor = df['volume'].mean()  # Можно улучшить
        time_factor = 1.0  # Можно добавить анализ времени
        
        return touches * 2 + volume_factor * 0.00001 + time_factor
    
    def _detect_squeeze(self, df: pd.DataFrame) -> bool:
        """Определение поджимки к уровню"""
        # Анализ последних свечей на сужение диапазона
        recent_candles = df.tail(10)
        ranges = recent_candles['high'] - recent_candles['low']
        atr = df['atr'].iloc[-1]
        
        # Если последние свечи имеют маленький диапазон относительно ATR
        small_ranges = (ranges < atr * 0.5).sum()
        return small_ranges >= 6  # 6 из 10 свечей с маленьким диапазоном
    
    def _detect_breakout(self, df: pd.DataFrame, support_levels: List, resistance_levels: List) -> Optional[Dict]:
        """Определение пробоя уровня"""
        current_price = df['close'].iloc[-1]
        previous_price = df['close'].iloc[-2]
        current_volume = df['volume'].iloc[-1]
        avg_volume = df['volume'].tail(20).mean()
        
        # Проверка пробоя сопротивления (long сигнал)
        for level in resistance_levels:
            if (previous_price <= level['price'] and 
                current_price > level['price'] * 1.001 and  # 0.1% пробой
                current_volume > avg_volume * 1.5):  # Увеличенный объем
                
                return {
                    'type': 'breakout_up',
                    'direction': 'long',
                    'level': level['price'],
                    'current_price': current_price,
                    'strength': level['strength'],
                    'volume_confirmation': current_volume / avg_volume
                }
        
        # Проверка пробоя поддержки (short сигнал)
        for level in support_levels:
            if (previous_price >= level['price'] and 
                current_price < level['price'] * 0.999 and  # 0.1% пробой
                current_volume > avg_volume * 1.5):  # Увеличенный объем
                
                return {
                    'type': 'breakout_down',
                    'direction': 'short',
                    'level': level['price'],
                    'current_price': current_price,
                    'strength': level['strength'],
                    'volume_confirmation': current_volume / avg_volume
                }
        
        return None
    
    async def should_buy(self, symbol: str, data: dict) -> bool:
        """Определение long сигнала"""
        breakout = data.get('breakout_signal')
        return (breakout and 
                breakout['direction'] == 'long' and 
                breakout['volume_confirmation'] > 1.3)
    
    async def should_sell(self, symbol: str, data: dict) -> bool:
        """Определение short сигнала"""
        breakout = data.get('breakout_signal')
        return (breakout and 
                breakout['direction'] == 'short' and 
                breakout['volume_confirmation'] > 1.3)


class FalseBreakoutStrategy(BaseStrategy):
    """
    Стратегия на ложные выносы
    - Определение ложного пробоя уровня
    - Анализ быстрого возврата к уровню
    - Торговля в противоположном направлении
    """
    
    def __init__(self, name: str, config: dict, exchange_manager):
        super().__init__(name, config, exchange_manager)
        self.min_volume_24h = config.get('min_volume_24h', 300_000_000)
        self.false_breakout_threshold = config.get('false_breakout_threshold', 0.005)  # 0.5%
        self.return_time_limit = config.get('return_time_limit', 5)  # 5 свечей
    
    async def analyze(self, symbol: str) -> Dict:
        """Анализ для поиска ложных пробоев"""
        try:
            # Проверка объема торгов
            ticker = await self.exchange_manager.get_ticker(symbol)
            if not ticker or float(ticker.get('quoteVolume', 0)) < self.min_volume_24h:
                return {}
            
            # Получение данных
            ohlcv = await self.exchange_manager.get_ohlcv(symbol, '15m', 200)
            if not ohlcv or len(ohlcv) < 100:
                return {}
            
            df = self._prepare_dataframe(ohlcv)
            
            # Поиск ложных пробоев
            false_breakout = self._detect_false_breakout(df)
            
            analysis = {
                'symbol': symbol,
                'current_price': df['close'].iloc[-1],
                'volume_24h': ticker.get('quoteVolume', 0),
                'false_breakout_signal': false_breakout,
                'timestamp': datetime.now()
            }
            
            if false_breakout:
                logging.info(f"🎯 {symbol}: Обнаружен ложный пробой - {false_breakout}")
            
            return analysis
            
        except Exception as e:
            logging.error(f"Ошибка анализа ложных пробоев {symbol}: {e}")
            return {}
    
    def _prepare_dataframe(self, ohlcv: List) -> pd.DataFrame:
        """Подготовка DataFrame"""
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        
        # Индикаторы
        df['sma_20'] = ta.trend.sma_indicator(df['close'], window=20)
        df['bb_upper'] = ta.volatility.bollinger_hband(df['close'], window=20)
        df['bb_lower'] = ta.volatility.bollinger_lband(df['close'], window=20)
        df['rsi'] = ta.momentum.rsi(df['close'], window=14)
        
        return df
    
    def _detect_false_breakout(self, df: pd.DataFrame) -> Optional[Dict]:
        """Определение ложного пробоя"""
        if len(df) < 20:
            return None
        
        recent_data = df.tail(10)
        
        # Поиск пробоя с последующим возвратом
        for i in range(2, len(recent_data)):
            current = recent_data.iloc[i]
            previous = recent_data.iloc[i-1]
            before_previous = recent_data.iloc[i-2]
            
            # Ложный пробой вверх (fake breakout up)
            if (current['high'] > previous['high'] * 1.003 and  # Пробой вверх на 0.3%
                current['close'] < current['open'] and  # Закрытие ниже открытия
                current['close'] < previous['high'] * 0.998):  # Возврат под уровень
                
                return {
                    'type': 'false_breakout_up',
                    'direction': 'short',
                    'fake_high': current['high'],
                    'return_level': previous['high'],
                    'current_price': current['close'],
                    'strength': self._calculate_false_breakout_strength(recent_data, i, 'up')
                }
            
            # Ложный пробой вниз (fake breakout down)
            if (current['low'] < previous['low'] * 0.997 and  # Пробой вниз на 0.3%
                current['close'] > current['open'] and  # Закрытие выше открытия
                current['close'] > previous['low'] * 1.002):  # Возврат над уровень
                
                return {
                    'type': 'false_breakout_down',
                    'direction': 'long',
                    'fake_low': current['low'],
                    'return_level': previous['low'],
                    'current_price': current['close'],
                    'strength': self._calculate_false_breakout_strength(recent_data, i, 'down')
                }
        
        return None
    
    def _calculate_false_breakout_strength(self, df: pd.DataFrame, index: int, direction: str) -> float:
        """Расчет силы ложного пробоя"""
        current = df.iloc[index]
        volume_factor = current['volume'] / df['volume'].mean()
        
        if direction == 'up':
            wick_size = (current['high'] - current['close']) / current['close']
        else:
            wick_size = (current['close'] - current['low']) / current['close']
        
        return volume_factor * 2 + wick_size * 100
    
    async def should_buy(self, symbol: str, data: dict) -> bool:
        """Long сигнал при ложном пробое вниз"""
        false_breakout = data.get('false_breakout_signal')
        return (false_breakout and 
                false_breakout['direction'] == 'long' and 
                false_breakout['strength'] > 2.0)
    
    async def should_sell(self, symbol: str, data: dict) -> bool:
        """Short сигнал при ложном пробое вверх"""
        false_breakout = data.get('false_breakout_signal')
        return (false_breakout and 
                false_breakout['direction'] == 'short' and 
                false_breakout['strength'] > 2.0)


class ImpulseStrategy(BaseStrategy):
    """
    Стратегия на импульсы
    - Определение начала импульсного движения
    - Анализ объема и силы движения
    - Быстрый вход в начале тренда
    """
    
    def __init__(self, name: str, config: dict, exchange_manager):
        super().__init__(name, config, exchange_manager)
        self.min_volume_24h = config.get('min_volume_24h', 300_000_000)
        self.impulse_threshold = config.get('impulse_threshold', 0.015)  # 1.5% движение
        self.volume_multiplier = config.get('volume_multiplier', 2.0)
    
    async def analyze(self, symbol: str) -> Dict:
        """Анализ для поиска импульсов"""
        try:
            # Проверка объема
            ticker = await self.exchange_manager.get_ticker(symbol)
            if not ticker or float(ticker.get('quoteVolume', 0)) < self.min_volume_24h:
                return {}
            
            # Данные
            ohlcv = await self.exchange_manager.get_ohlcv(symbol, '5m', 100)
            if not ohlcv or len(ohlcv) < 50:
                return {}
            
            df = self._prepare_dataframe(ohlcv)
            
            # Определение импульса
            impulse_signal = self._detect_impulse(df)
            
            analysis = {
                'symbol': symbol,
                'current_price': df['close'].iloc[-1],
                'volume_24h': ticker.get('quoteVolume', 0),
                'impulse_signal': impulse_signal,
                'timestamp': datetime.now()
            }
            
            if impulse_signal:
                logging.info(f"⚡ {symbol}: Обнаружен импульс - {impulse_signal}")
            
            return analysis
            
        except Exception as e:
            logging.error(f"Ошибка анализа импульсов {symbol}: {e}")
            return {}
    
    def _prepare_dataframe(self, ohlcv: List) -> pd.DataFrame:
        """Подготовка данных"""
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        
        # Расчет изменения цены и объема
        df['price_change'] = df['close'].pct_change()
        df['volume_ma'] = df['volume'].rolling(window=20).mean()
        df['price_ma'] = df['close'].rolling(window=10).mean()
        
        return df
    
    def _detect_impulse(self, df: pd.DataFrame) -> Optional[Dict]:
        """Определение импульсного движения"""
        if len(df) < 20:
            return None
        
        current = df.iloc[-1]
        previous = df.iloc[-2]
        
        # Расчет силы движения
        price_move = abs(current['price_change'])
        volume_factor = current['volume'] / current['volume_ma'] if current['volume_ma'] > 0 else 1
        
        # Импульс вверх
        if (current['price_change'] > self.impulse_threshold and
            volume_factor > self.volume_multiplier and
            current['close'] > current['price_ma']):
            
            return {
                'type': 'impulse_up',
                'direction': 'long',
                'price_move': price_move,
                'volume_factor': volume_factor,
                'current_price': current['close'],
                'strength': price_move * volume_factor
            }
        
        # Импульс вниз
        if (current['price_change'] < -self.impulse_threshold and
            volume_factor > self.volume_multiplier and
            current['close'] < current['price_ma']):
            
            return {
                'type': 'impulse_down',
                'direction': 'short',
                'price_move': price_move,
                'volume_factor': volume_factor,
                'current_price': current['close'],
                'strength': price_move * volume_factor
            }
        
        return None
    
    async def should_buy(self, symbol: str, data: dict) -> bool:
        """Long сигнал при импульсе вверх"""
        impulse = data.get('impulse_signal')
        return (impulse and 
                impulse['direction'] == 'long' and 
                impulse['strength'] > 0.05)
    
    async def should_sell(self, symbol: str, data: dict) -> bool:
        """Short сигнал при импульсе вниз"""
        impulse = data.get('impulse_signal')
        return (impulse and 
                impulse['direction'] == 'short' and 
                impulse['strength'] > 0.05)