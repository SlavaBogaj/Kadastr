# utils/utils.py
# -- coding: utf-8 --

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional

# Імпортуємо систему обробки помилок
from utils.errors import (
    handle_parser_errors,
    error_context
)

# Ініціалізуємо логер
logger = logging.getLogger(__name__)

def kadast_list_dowlands(path: str) -> list[str]:
    """Завантажує список кадастрових номерів з файлу та прибирає ':'"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            kadast_list = [
                line.strip().replace(":", "")  # прибираємо всі двокрапки
                for line in f
                if line.strip()
            ]
        return kadast_list
    except Exception as e:
        logger.error(f"❌ Помилка при завантаженні списку кадастрових номерів: {e}")
        return []

@handle_parser_errors(parser_type='geojson_converter')
def load_json_file(self, file_path: Path, file_description: str = "JSON") -> Optional[Dict[str, Any]]:
    """
    Безпечне завантаження JSON файлу з обробкою помилок.

    Args:
        file_path: Шлях до JSON файлу
        file_description: Опис файлу для логування

    Returns:
        Словник з даними JSON або None при помилці
    """
    with error_context(file_path=str(file_path), operation="loading", parser_type="json"):
        if not file_path.exists():
            self.logger.warning(f"{file_description} файл не існує: {file_path}")
            return None

        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        self.logger.debug(f"{file_description} файл успішно завантажено: {file_path}")
        return data
    
def normalize_cadastral_number_for_filename(cadastral_number: str) -> str:
    """Нормалізує кадастровий номер, замінюючи ':' на '' для використання в назвах файлів."""
    return cadastral_number.replace(':', '')

def load_cadastral_numbers(file_path: Path) -> list[str]:
    """
    Завантажує унікальні кадастрові номери з файлу.
    Викликає clean_cadastral_numbers_file перед завантаженням.
    """
    try:
        clean_cadastral_numbers_file(file_path) # Спочатку очищуємо файл
        with open(file_path, 'r', encoding='utf-8') as f:
            cadastr_numbers = [line.strip() for line in f if line.strip()]
        
        if not cadastr_numbers:
            logging.warning(f"Файл з кадастровими номерами '{file_path.name}' порожній після очищення. Немає номерів для обробки.")
        else:
            logging.info(f"Завантажено {len(cadastr_numbers)} унікальних кадастрових номерів для обробки з '{file_path.name}'.")
        return cadastr_numbers
    except FileNotFoundError:
        logging.error(f"Не вдалося завантажити кадастрові номери: файл '{file_path.name}' не знайдено.")
        return [] # Повертаємо порожній список, якщо файл не знайдено
    except Exception as e:
        logging.error(f"Неочікувана помилка при завантаженні кадастрових номерів з '{file_path.name}': {e}", exc_info=True)
        return []
    
def clean_cadastral_numbers_file(file_path: Path):
    """
    Видаляє дублікати з файлу кадастрових номерів і зберігає оновлений файл.
    Також перевіряє, чи файл існує та не порожній після очищення.
    """
    logging.info(f"Перевірка та очищення файлу '{file_path.name}' від дублікатів...")
    try:
        # Читаємо всі рядки, видаляємо пробіли та пропускаємо порожні рядки
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = [line.strip() for line in f if line.strip()]
        
        # Використовуємо set для швидкого виявлення дублікатів
        unique_numbers = []
        seen = set()
        for number in lines:
            if number not in seen:
                unique_numbers.append(number)
                seen.add(number)
        
        if len(unique_numbers) < len(lines):
            removed_count = len(lines) - len(unique_numbers)
            logging.warning(f"Знайдено та видалено {removed_count} дублікатів у файлі '{file_path.name}'.")
            # Записуємо унікальні номери назад у файл
            with open(file_path, 'w', encoding='utf-8') as f:
                for number in unique_numbers:
                    f.write(number + '\n')
            logging.info(f"Файл '{file_path.name}' успішно оновлено без дублікатів.")
        else:
            logging.info(f"У файлі '{file_path.name}' дублікатів не знайдено.")
        
        if not unique_numbers:
            logging.warning(f"Файл '{file_path.name}' порожній після очищення.")
            # Можна кинути виняток, якщо порожній файл є критичним,
            # але тут ми просто логуємо попередження.

    except FileNotFoundError:
        logging.error(f"Файл '{file_path.name}' не знайдено для очищення дублікатів. Переконайтеся, що він існує за шляхом: {file_path}")
        raise # Повторно кидаємо виняток, бо без файлу кадастрових номерів робота неможлива
    except Exception as e:
        logging.error(f"Помилка під час очищення файлу '{file_path.name}': {e}", exc_info=True)
        raise # Повторно кидаємо виняток при інших помилках