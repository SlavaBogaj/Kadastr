# utils/parsers/utils.py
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