"""
Специализированный менеджер для работы с фьючерсами Binance
Фокус на высоколиквидные пары с оборотом 300М$+
"""

import asyncio
import logging
from typing import Dict, List, Optional, Tuple
import ccxt.async_support as ccxt
from datetime import datetime, timedelta


class BinanceFuturesManager:
    def __init__(self, config_manager):
        self.config = config_manager
        self.exchange = None
        self.active_pairs = []
        self.min_volume_24h = 300_000_000  # 300 млн долларов
        self.initialize_exchange()
    
    def initialize_exchange(self):
        """Инициализация подключения к Binance Futures"""
        try:
            binance_config = self.config.get_exchange_config('binance')
            
            api_key = (binance_config.get('api_key') or '').strip()
            secret = (binance_config.get('secret') or '').strip()
            sandbox_enabled = binance_config.get('sandbox', True)

            exchange_params = {
                'enableRateLimit': True,
                'options': {
                    'defaultType': 'future',
                    'adjustForTimeDifference': True,
                },
            }

            if sandbox_enabled:
                exchange_params['sandbox'] = True
            if api_key and not api_key.upper().startswith('YOUR_'):
                exchange_params['apiKey'] = api_key
            if secret and not secret.upper().startswith('YOUR_'):
                exchange_params['secret'] = secret

            self.exchange = ccxt.binance(exchange_params)

            if hasattr(self.exchange, 'set_sandbox_mode'):
                self.exchange.set_sandbox_mode(sandbox_enabled)
            logging.info("✅ Binance Futures инициализирован")
            
        except Exception as e:
            logging.error(f"❌ Ошибка инициализации Binance Futures: {e}")
    
    async def get_high_volume_pairs(self) -> List[str]:
        """Получение пар с высоким объемом торгов (300М$+)"""
        try:
            if not self.exchange:
                return []
            
            # Получение всех тикеров
            tickers = await self.exchange.fetch_tickers()
            
            high_volume_pairs = []
            
            for symbol, ticker in tickers.items():
                # Фильтр только USDT пары
                if '/USDT' not in symbol:
                    continue
                
                # Проверка объема торгов за 24ч
                volume_24h = ticker.get('quoteVolume', 0)
                if volume_24h and float(volume_24h) >= self.min_volume_24h:
                    high_volume_pairs.append({
                        'symbol': symbol,
                        'volume_24h': float(volume_24h),
                        'price': ticker.get('last', 0),
                        'change_24h': ticker.get('percentage', 0)
                    })
            
            # Сортировка по объему
            high_volume_pairs.sort(key=lambda x: x['volume_24h'], reverse=True)
            
            # Обновление активных пар
            self.active_pairs = [pair['symbol'] for pair in high_volume_pairs[:50]]  # ТОП-50
            
            logging.info(f"✅ Найдено {len(high_volume_pairs)} пар с высоким объемом")
            
            return self.active_pairs
            
        except Exception as e:
            logging.error(f"❌ Ошибка получения пар с высоким объемом: {e}")
            return []
    
    async def get_ticker(self, symbol: str) -> Optional[dict]:
        """Получение тикера для символа"""
        try:
            if not self.exchange:
                return None
            
            ticker = await self.exchange.fetch_ticker(symbol)
            return ticker
            
        except Exception as e:
            logging.error(f"Ошибка получения тикера {symbol}: {e}")
            return None
    
    async def get_ohlcv(self, symbol: str, timeframe: str = '1h', limit: int = 100) -> Optional[List]:
        """Получение OHLCV данных"""
        try:
            if not self.exchange:
                return None
            
            ohlcv = await self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            return ohlcv
            
        except Exception as e:
            logging.error(f"Ошибка получения OHLCV {symbol}: {e}")
            return None
    
    async def get_order_book(self, symbol: str, limit: int = 20) -> Optional[dict]:
        """Получение стакана ордеров"""
        try:
            if not self.exchange:
                return None
            
            order_book = await self.exchange.fetch_order_book(symbol, limit)
            return order_book
            
        except Exception as e:
            logging.error(f"Ошибка получения стакана {symbol}: {e}")
            return None
    
    async def get_funding_rate(self, symbol: str) -> Optional[dict]:
        """Получение ставки финансирования"""
        try:
            if not self.exchange:
                return None
            
            funding_rate = await self.exchange.fetch_funding_rate(symbol)
            return funding_rate
            
        except Exception as e:
            logging.error(f"Ошибка получения ставки финансирования {symbol}: {e}")
            return None
    
    async def get_open_interest(self, symbol: str) -> Optional[dict]:
        """Получение открытого интереса"""
        try:
            if not self.exchange:
                return None
            
            # Примечание: не все биржи поддерживают этот метод
            # Можно использовать публичное API Binance
            return None
            
        except Exception as e:
            logging.error(f"Ошибка получения открытого интереса {symbol}: {e}")
            return None
    
    async def analyze_market_structure(self, symbol: str) -> Dict:
        """Анализ рыночной структуры"""
        try:
            # Получение различных таймфреймов
            h1_data = await self.get_ohlcv(symbol, '1h', 100)
            m15_data = await self.get_ohlcv(symbol, '15m', 100)
            m5_data = await self.get_ohlcv(symbol, '5m', 100)
            
            ticker = await self.get_ticker(symbol)
            order_book = await self.get_order_book(symbol, 50)
            funding_rate = await self.get_funding_rate(symbol)
            
            if not all([h1_data, m15_data, m5_data, ticker]):
                return {}
            
            analysis = {
                'symbol': symbol,
                'current_price': ticker['last'],
                'volume_24h': ticker.get('quoteVolume', 0),
                'change_24h': ticker.get('percentage', 0),
                'h1_data': h1_data,
                'm15_data': m15_data,
                'm5_data': m5_data,
                'order_book': order_book,
                'funding_rate': funding_rate,
                'timestamp': datetime.now(),
                'market_cap_rank': self._get_market_cap_rank(symbol)
            }
            
            return analysis
            
        except Exception as e:
            logging.error(f"Ошибка анализа рыночной структуры {symbol}: {e}")
            return {}
    
    def _get_market_cap_rank(self, symbol: str) -> int:
        """Примерное определение ранга по капитализации"""
        # Упрощенный подход - можно улучшить интеграцией с CoinGecko API
        top_coins = {
            'BTC/USDT': 1, 'ETH/USDT': 2, 'BNB/USDT': 3, 'XRP/USDT': 4, 'SOL/USDT': 5,
            'ADA/USDT': 6, 'DOGE/USDT': 7, 'AVAX/USDT': 8, 'TRX/USDT': 9, 'LINK/USDT': 10,
            'DOT/USDT': 11, 'MATIC/USDT': 12, 'UNI/USDT': 13, 'LTC/USDT': 14, 'ATOM/USDT': 15,
            'XLM/USDT': 16, 'NEAR/USDT': 17, 'ALGO/USDT': 18, 'VET/USDT': 19, 'FIL/USDT': 20
        }
        
        return top_coins.get(symbol, 999)
    
    async def get_market_sentiment(self, symbol: str) -> Dict:
        """Анализ настроений рынка"""
        try:
            funding_rate = await self.get_funding_rate(symbol)
            order_book = await self.get_order_book(symbol, 100)
            
            sentiment = {
                'symbol': symbol,
                'funding_sentiment': 'neutral',
                'order_book_sentiment': 'neutral',
                'overall_sentiment': 'neutral'
            }
            
            # Анализ ставки финансирования
            if funding_rate and funding_rate.get('fundingRate'):
                rate = float(funding_rate['fundingRate'])
                if rate > 0.0005:  # 0.05%
                    sentiment['funding_sentiment'] = 'bearish'  # Высокая ставка = медвежий настрой
                elif rate < -0.0005:
                    sentiment['funding_sentiment'] = 'bullish'  # Отрицательная ставка = бычий настрой
            
            # Анализ стакана
            if order_book:
                bids = order_book.get('bids', [])
                asks = order_book.get('asks', [])
                
                if len(bids) > 0 and len(asks) > 0:
                    bid_volume = sum([float(bid[1]) for bid in bids[:20]])
                    ask_volume = sum([float(ask[1]) for ask in asks[:20]])
                    
                    if bid_volume > ask_volume * 1.2:
                        sentiment['order_book_sentiment'] = 'bullish'
                    elif ask_volume > bid_volume * 1.2:
                        sentiment['order_book_sentiment'] = 'bearish'
            
            return sentiment
            
        except Exception as e:
            logging.error(f"Ошибка анализа настроений {symbol}: {e}")
            return {}
    
    async def scan_all_pairs(self) -> List[Dict]:
        """Сканирование всех активных пар"""
        try:
            if not self.active_pairs:
                await self.get_high_volume_pairs()
            
            results = []
            
            # Ограничиваем количество одновременных запросов
            semaphore = asyncio.Semaphore(5)
            
            async def analyze_pair(symbol):
                async with semaphore:
                    try:
                        analysis = await self.analyze_market_structure(symbol)
                        if analysis:
                            sentiment = await self.get_market_sentiment(symbol)
                            analysis.update(sentiment)
                            results.append(analysis)
                    except Exception as e:
                        logging.error(f"Ошибка анализа {symbol}: {e}")
            
            # Анализ ТОП-30 пар по объему
            tasks = [analyze_pair(symbol) for symbol in self.active_pairs[:30]]
            await asyncio.gather(*tasks, return_exceptions=True)
            
            logging.info(f"✅ Просканировано {len(results)} пар")
            return results
            
        except Exception as e:
            logging.error(f"❌ Ошибка сканирования пар: {e}")
            return []
    
    async def close(self):
        """Закрытие подключения"""
        if self.exchange:
            try:
                await self.exchange.close()
                logging.info("✅ Подключение к Binance Futures закрыто")
            except Exception as e:
                logging.error(f"❌ Ошибка закрытия подключения: {e}")
    
    async def test_connection(self) -> bool:
        """Тестирование подключения"""
        try:
            if not self.exchange:
                return False
            
            await self.exchange.load_markets()
            logging.info("✅ Подключение к Binance Futures успешно")
            return True
            
        except Exception as e:
            logging.error(f"❌ Ошибка подключения к Binance Futures: {e}")
            return False
