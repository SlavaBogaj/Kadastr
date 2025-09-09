# -- main.py --
# -- coding: utf-8 --
"""
Основний файл для запуску додатку.
Цей файл імплементує логіку запуску парсера кадастрових номерів.
"""

from utils.loggers.logger_config import setup_logging
from app import main as app_main # Імпортуємо головну функцію з app.py

if __name__ == "__main__":
    setup_logging()
    app_main()