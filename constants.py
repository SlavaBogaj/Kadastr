# constants.py
# -*- coding: utf-8 -*-

"""
Файл для зберігання загальних констант, які використовуються в проєкті.
"""
import pathlib
from utils.config.config_manager import load_config

# Шляхи до директорій
ROOT_DIR = pathlib.Path(__file__).parent
CONFIG_DIR = ROOT_DIR / "config"
LOG_DIR = ROOT_DIR / "logg"

# Шляхи до директорій з сирими данними
DATA_DIR_RAW = ROOT_DIR / "data" / "raw_data"

# Шляхи до директорій данними результатів
DATA_DIR_RESULT = ROOT_DIR / "data" / "result_data"

# Шляхи до директорій переліків угідь
DATA_DIR_LAND_CLASSIFIER = ROOT_DIR / "land_classifier"

# Назви файлів парсера кадастрових номерів
CONFIG = "config.yaml"
LOG_FILE_KADASTR_LIST = "parser_kadastr_list.log"

# Назва директорії для збереження експлікації угідь
EXPLICATION_DIR = DATA_DIR_RESULT / "explication"

# Назва директорії для збереження відомостей земельних ділянок
LAND_DIR = DATA_DIR_RESULT / "land_info"

# Назви файлів парсера угідь
FILE_EXPLICATION_OLD = "land_classifier_old.txt"
FILE_EXPLICATION_NEW = "land_classifier_new.txt"

# Ці значення будуть завантажені динамічно, коли потрібно буде
try:
    config = load_config(CONFIG_DIR / CONFIG)
    PDF_FILE_KADASTR_LIST = config.get("PDF_FILE_KADASTR_LIST")
    FLAG_DEBUG = config.get("FLAG_DEBUG", False)
    FLAG_PDF_OR_TEXT_LIST = config.get("PDF_OR_TEXT_LIST", True)
    URL_TEMPLATE = config.get("URL_TEMPLATE", "https://e.land.gov.ua/back/cadaster/?cad_num=")
    DOWNLOAD_TIMEOUT_SECONDS = config.get("DOWNLOAD_TIMEOUT_SECONDS", 60)
    WEB_ELEMENT_TIMEOUT_SECONDS = config.get("WEB_ELEMENT_TIMEOUT_SECONDS", 30)
    PAUSE_BETWEEN_REQUESTS_SECONDS = config.get("PAUSE_BETWEEN_REQUESTS_SECONDS", 1)
    DOWNLOAD_PDF_ENABLED = config.get("DOWNLOAD_PDF", False)
    PDF_BUTTON_TEXT = config.get("PDF_BUTTON_TEXT", "Завантажити документ в PDF")
    
    # DRIVER_DOWNLOAD_PATH тепер буде DATA_DIR_RAW (базова папка для всіх завантажень)
    # Конкретні папки для кадастрових номерів створюються динамічно
    DRIVER_DOWNLOAD_PATH = DATA_DIR_RAW
    
except Exception as e:
    print(f"Помилка завантаження конфігурації: {e}")
    # Значення за замовчуванням
    PDF_FILE_KADASTR_LIST = None
    FLAG_DEBUG = False
    FLAG_PDF_OR_TEXT_LIST = True
    URL_TEMPLATE = "https://e.land.gov.ua/back/cadaster/?cad_num="
    DOWNLOAD_TIMEOUT_SECONDS = 60
    WEB_ELEMENT_TIMEOUT_SECONDS = 30
    PAUSE_BETWEEN_REQUESTS_SECONDS = 1
    DOWNLOAD_PDF_ENABLED = False
    PDF_BUTTON_TEXT = "Завантажити документ в PDF"
    DRIVER_DOWNLOAD_PATH = DATA_DIR_RAW

if FLAG_PDF_OR_TEXT_LIST:
    # Шлях до файлу з витягнутими кадастровими номерами
    DATA_FILE_KADASTR_LIST = DATA_DIR_RESULT / "kadastr_numbers.txt"
else:
    # Шлях до файлу з витягнутими кадастровими номерами
    DATA_FILE_KADASTR_LIST = DATA_DIR_RAW / "kadastr_numbers.txt"

USER_HOME_DIR = pathlib.Path.home()