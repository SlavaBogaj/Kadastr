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
PDF_FILE_KADASTR_LIST = load_config(CONFIG_DIR / CONFIG).get("PDF_FILE_KADASTR_LIST")
FLAG_DEBUG = load_config(CONFIG_DIR / CONFIG).get("FLAG_DEBUG")
FLAG_PDF_OR_TEXT_LIST = load_config(CONFIG_DIR / CONFIG).get("PDF_OR_TEXT_LIST")

if FLAG_PDF_OR_TEXT_LIST:
    # Шлях до файлу з витягнутими кадастровими номерами
    DATA_FILE_KADASTR_LIST = DATA_DIR_RESULT / "kadastr_numbers.txt"
else:
    # Шлях до файлу з витягнутими кадастровими номерами
    DATA_FILE_KADASTR_LIST = DATA_DIR_RAW / "kadastr_numbers.txt"