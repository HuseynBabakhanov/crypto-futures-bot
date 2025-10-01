"""
Настройка логирования для крипто бота
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Dict, Any


def setup_logging(config: Dict[str, Any] = None):
    """
    Настройка системы логирования
    
    Args:
        config: Конфигурация логирования
    """
    if config is None:
        config = {
            'level': 'INFO',
            'file': 'data/bot.log'
        }
    
    # Создание директории для логов
    log_file = Path(config.get('file', 'data/bot.log'))
    log_file.parent.mkdir(parents=True, exist_ok=True)
    
    # Уровень логирования
    level = getattr(logging, config.get('level', 'INFO').upper())
    
    # Формат сообщений
    formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Корневой логгер
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Очистка существующих обработчиков
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Консольный обработчик
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(level)
    root_logger.addHandler(console_handler)
    
    # Файловый обработчик с ротацией
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)
    root_logger.addHandler(file_handler)
    
    # Настройка логгеров сторонних библиотек
    logging.getLogger('ccxt').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('requests').setLevel(logging.WARNING)
    
    logging.info("📝 Логирование настроено успешно")


def get_logger(name: str) -> logging.Logger:
    """Получение логгера с заданным именем"""
    return logging.getLogger(name)


class ColoredFormatter(logging.Formatter):
    """Цветной форматтер для консоли"""
    
    # Цвета ANSI
    COLORS = {
        'DEBUG': '\033[36m',     # Cyan
        'INFO': '\033[32m',      # Green
        'WARNING': '\033[33m',   # Yellow
        'ERROR': '\033[31m',     # Red
        'CRITICAL': '\033[35m',  # Magenta
        'RESET': '\033[0m'       # Reset
    }
    
    def format(self, record):
        # Добавление цвета к уровню логирования
        if record.levelname in self.COLORS:
            record.levelname = (
                f"{self.COLORS[record.levelname]}"
                f"{record.levelname}"
                f"{self.COLORS['RESET']}"
            )
        
        return super().format(record)


def setup_colored_logging(config: Dict[str, Any] = None):
    """Настройка цветного логирования для консоли"""
    if config is None:
        config = {
            'level': 'INFO',
            'file': 'data/bot.log'
        }
    
    # Создание директории для логов
    log_file = Path(config.get('file', 'data/bot.log'))
    log_file.parent.mkdir(parents=True, exist_ok=True)
    
    # Уровень логирования
    level = getattr(logging, config.get('level', 'INFO').upper())
    
    # Форматтеры
    colored_formatter = ColoredFormatter(
        '%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    file_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Корневой логгер
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Очистка существующих обработчиков
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Цветной консольный обработчик
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(colored_formatter)
    console_handler.setLevel(level)
    root_logger.addHandler(console_handler)
    
    # Файловый обработчик без цветов
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setFormatter(file_formatter)
    file_handler.setLevel(level)
    root_logger.addHandler(file_handler)
    
    # Настройка логгеров сторонних библиотек
    logging.getLogger('ccxt').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('requests').setLevel(logging.WARNING)
    logging.getLogger('telegram').setLevel(logging.WARNING)
    
    logging.info("🌈 Цветное логирование настроено успешно")