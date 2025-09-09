# utils/loggers/logger_config.py
# -*- coding: utf-8 -*-
"""
Модуль для налаштування логування з покращеною обробкою помилок.
"""

import logging
import logging.handlers
import pathlib
import colorlog
from typing import Optional

# Імпортуємо систему обробки помилок
from utils.errors import (
    LoggingError,
    FileProcessingError,
    safe_execute,
    handle_parser_errors
)

from constants import FLAG_DEBUG, LOG_DIR, LOG_FILE_KADASTR_LIST


@handle_parser_errors(reraise_as=LoggingError)
def setup_logging(log_dir: str = LOG_DIR, 
                 log_file_name: str = LOG_FILE_KADASTR_LIST,
                 log_level: int = logging.INFO) -> logging.Logger:
    """
    Налаштовує логування для скрипту з покращеною обробкою помилок.
    
    Args:
        log_dir: Директорія для лог-файлів
        log_file_name: Ім'я лог-файлу
        log_level: Рівень логування
        
    Returns:
        Налаштований логгер
        
    Raises:
        LoggingError: При помилках налаштування логування
    """
    # Створюємо директорію для логів
    log_path = pathlib.Path(log_dir)
    
    def create_log_dir():
        log_path.mkdir(parents=True, exist_ok=True)
    
    safe_execute(
        create_log_dir,
        context={'operation': 'create_log_directory', 'file_path': str(log_path)}
    )
    
    # Отримуємо кореневий логгер
    logger = logging.getLogger()
    logger.setLevel(log_level)
    
    # Якщо обробники вже налаштовані, не додаємо дублікати
    if logger.handlers:
        for handler in logger.handlers[:]:
            logger.removeHandler(handler)
            handler.close()
    
    try:
        # Налаштування консольного обробника
        _setup_console_handler(logger)
        
        # Налаштування файлового обробника
        _setup_file_handler(logger, log_path, log_file_name)
        
        logger.info("Система логування успішно ініціалізована")
        return logger
        
    except Exception as e:
        raise LoggingError(
            f"Помилка налаштування логування: {e}",
            log_file=str(log_path / log_file_name)
        )


def _setup_console_handler(logger: logging.Logger):
    """Налаштовує консольний обробник з кольорами."""
    formatter = colorlog.ColoredFormatter(
        "%(log_color)s%(asctime)s - %(name)s:%(lineno)d - %(levelname)s - %(message)s%(reset)s",
        log_colors={
            'DEBUG': 'cyan',
            'INFO': 'green',
            'WARNING': 'yellow',
            'ERROR': 'red',
            'CRITICAL': 'red,bg_white',
        }
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)


def _setup_file_handler(logger: logging.Logger, 
                       log_path: pathlib.Path, 
                       log_file_name: str,
                       flag_debug: bool = FLAG_DEBUG):
    """Налаштовує файловий обробник."""
    try:
        file_handler = logging.handlers.RotatingFileHandler(
            log_path / log_file_name,
            maxBytes=5 * 1024 * 1024,  # 5MB
            backupCount=5,
            encoding='utf-8'
        )
        
        # Різні формати залежно від DEBUG режиму
        if flag_debug:
            file_formatter = logging.Formatter(
                "%(asctime)s - %(name)s:%(funcName)s:%(lineno)d - %(levelname)s - %(message)s"
            )
        else:
            file_formatter = logging.Formatter(
                "%(asctime)s - %(levelname)s - %(message)s"
            )
        
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
        
    except (OSError, IOError) as e:
        raise LoggingError(
            f"Неможливо створити файловий обробник: {e}",
            log_file=str(log_path / log_file_name),
            handler_type="file"
        )


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Повертає логгер з вказаним іменем.
    
    Args:
        name: Ім'я логгера (за замовчуванням - ім'я модуля)
        
    Returns:
        Налаштований логгер
    """
    return logging.getLogger(name)


def set_debug_level():
    """Встановлює DEBUG рівень для всіх логгерів."""
    logging.getLogger().setLevel(logging.DEBUG)
    logging.info("Рівень логування змінено на DEBUG")


def add_custom_handler(handler: logging.Handler, 
                      formatter: Optional[logging.Formatter] = None):
    """
    Додає користувацький обробник до кореневого логгера.
    
    Args:
        handler: Обробник для додавання
        formatter: Форматер для обробника
    """
    try:
        if formatter:
            handler.setFormatter(formatter)
        
        logging.getLogger().addHandler(handler)
        logging.info(f"Додано користувацький обробник: {type(handler).__name__}")
        
    except Exception as e:
        raise LoggingError(
            f"Помилка додавання користувацького обробника: {e}",
            handler_type=type(handler).__name__
        )