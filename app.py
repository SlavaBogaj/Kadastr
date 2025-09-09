# utils/app.py
# -*- coding: utf-8 -*-

import logging

# Імпортуємо систему обробки помилок
from utils.errors import (
    ParserError,
    ConfigError,
    handle_parser_errors,
    error_context,
    safe_execute
)

from utils.parsers.geojson_creator import GeoJSONCreator

from utils.parsers.parser_list_kadastr_numbers import (
    extract_cadastr_numbers,
    save_to_file,
)

from utils.parsers.parser_explication import process_all_files

from utils.parsers.parser_information_about_the_land_plot import process_all_land_files

from utils.config.config_manager import load_project_config

from utils.utils import kadast_list_dowlands

# Імпортуємо константи правильно
import constants

logger = logging.getLogger(__name__)


@handle_parser_errors()
def run_parser_list_kadastr():
    """
    Функція для запуску парсера кадастрових номерів з покращеною обробкою помилок.
    """
    logger.info("--- Початок виконання: Парсер кадастрових номерів ---")
    
    if constants.FLAG_PDF_OR_TEXT_LIST:
        with error_context(operation="kadastral_parsing", parser_type="pdf"):
            # Завантажуємо конфігурацію
            config = safe_execute(
                load_project_config,
                default_value={},
                context={'operation': 'load_config'}
            )
            
            if not config:
                logger.error("Не вдалося завантажити конфігурацію")
                return
            
            # Формуємо шлях до PDF файлу
            pdf_file = config.get("PDF_FILE_KADASTR_LIST")
            if not pdf_file:
                raise ConfigError("Не знайдено параметр PDF_FILE_KADASTR_LIST у конфігурації")
            
            pdf_path = constants.DATA_DIR_RAW / pdf_file
            
            logger.info(f"Використовується PDF файл: {pdf_path}")
            
            # Витягуємо номери
            found_numbers = extract_cadastr_numbers(str(pdf_path))
            
            if found_numbers:
                save_to_file(found_numbers, str(constants.DATA_FILE_KADASTR_LIST))
                logger.info(f"✅ Оброблено {len(found_numbers)} кадастрових номерів")
            else:
                logger.warning("⚠️ Немає кадастрових номерів для збереження")
    else:
        with error_context(operation="kadastral_parsing", parser_type="text"):
            # Завантажуємо список кадастрових номерів з текстового файлу
            found_numbers = kadast_list_dowlands(str(constants.DATA_FILE_KADASTR_LIST))
            
            if found_numbers:
                logger.info(f"✅ Завантажено {len(found_numbers)} кадастрових номерів з текстового файлу")
            else:
                logger.warning("⚠️ Немає кадастрових номерів у текстовому файлі")
    
    logger.info("--- Завершення: Парсер кадастрових номерів ---")


@handle_parser_errors()
def run_parser_explication():
    """
    Функція для запуску парсера експлікації з покращеною обробкою помилок.
    """
    logger.info("--- Початок виконання: Парсер експлікації ---")
    
    with error_context(operation="explication_parsing", parser_type="html"):
        # Завантажуємо конфігурацію
        config = load_project_config()
        flag_debug = config.get("FLAG_DEBUG", True)
        
        logger.info(f"Debug режим: {'Увімкнено' if flag_debug else 'Вимкнено'}")
        
        # Запускаємо парсер
        results = process_all_files(flag_debug=flag_debug)
        
        if results:
            logger.info(f"✅ Успішно оброблено {len(results)} файлів експлікації")
        else:
            logger.warning("⚠️ Не оброблено жодного файлу експлікації")
    
    logger.info("--- Завершення: Парсер експлікації ---")

@handle_parser_errors()
def run_parser_land():
    """
    Функція для запуску парсера інформації про земельні ділянки.
    """
    logger.info("--- Початок виконання: Парсер інформації про земельні ділянки ---")
    
    with error_context(operation="land_parsing", parser_type="pdf"):
        # Завантажуємо конфігурацію
        config = load_project_config()
        flag_debug = config.get("FLAG_DEBUG", True)
        
        logger.info(f"Debug режим: {'Увімкнено' if flag_debug else 'Вимкнено'}")
        
        # Запускаємо парсер земельних ділянок
        results = process_all_land_files(flag_debug=flag_debug)
        
        if results:
            logger.info(f"✅ Успішно оброблено {len(results)} файлів з інформацією про земельні ділянки")
        else:
            logger.warning("⚠️ Не оброблено жодного файлу з інформацією про земельні ділянки")
    
    logger.info("--- Завершення: Парсер інформації про земельні ділянки ---")
    
@handle_parser_errors()
def run_geojson_creation():
    """
    Функція для запуску створення GeoJSON файлів.
    """
    logger.info("--- Початок виконання: Створення GeoJSON файлів ---")
    
    with error_context(operation="geojson_creation", parser_type="geojson"):
        # Завантажуємо конфігурацію
        config = load_project_config()
        flag_debug = config.get("FLAG_DEBUG", True)
        
        logger.info(f"Debug режим: {'Увімкнено' if flag_debug else 'Вимкнено'}")
        
        # Завантажуємо список кадастрових номерів
        kadastral_numbers = kadast_list_dowlands(str(constants.DATA_FILE_KADASTR_LIST))
        
        if not kadastral_numbers:
            logger.warning("Не знайдено кадастрових номерів для обробки")
            return
            
        logger.info(f"Створення GeoJSON для {len(kadastral_numbers)} кадастрових номерів")
        
        # Створюємо GeoJSON Creator
        creator = GeoJSONCreator()
        
        # Готуємо конфігурації для кожного номера
        configs = []
        for kadastral_number in kadastral_numbers:
            configs.append({
                "geometry_file": constants.DATA_DIR_RAW / f"{kadastral_number}" / f"{kadastral_number}.json",
                "area_file": constants.DATA_DIR_RESULT / "explication" / f"{kadastral_number}.json",
                "cadastral_file": constants.DATA_DIR_RESULT / "land_info" / f"{kadastral_number}.json",
                "output_file": constants.DATA_DIR_RESULT / "geojson" / f"{kadastral_number}.geojson"
            })
            
        # Створюємо GeoJSON файли
        results = creator.batch_create_geojson(configs)
        
        if results:
            success_count = sum(1 for success in results.values() if success)
            logger.info(f"✅ Успішно створено {success_count} GeoJSON файлів")
        else:
            logger.warning("⚠️ Не створено жодного GeoJSON файлу")
    
    logger.info("--- Завершення: Створення GeoJSON файлів ---")


def main():
    """
    Основна функція-диспетчер для запуску додатку з централізованою обробкою помилок.
    """
    logger.info("🚀 Запуск додатку обробки кадастрових даних")
    
    try:
        # Спочатку парсимо список кадастрових номерів
        run_parser_list_kadastr()
        
        # Потім парсимо експлікації
        run_parser_explication()
        
        # Нарешті парсимо інформацію про земельні ділянки
        run_parser_land()

        # Додаємо виклик створення GeoJSON файлів
        run_geojson_creation()

        logger.info("✅ Додаток успішно завершив роботу")
        
    except ParserError as e:
        logger.error(f"❌ Помилка парсера: {e}")
        if hasattr(e, 'file_path') and e.file_path:
            logger.error(f"Файл: {e.file_path}")
        if hasattr(e, 'details') and e.details:
            logger.error(f"Деталі: {e.details}")
        raise
        
    except Exception as e:
        logger.critical(f"💥 Критична помилка: {e}")
        raise