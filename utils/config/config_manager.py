# utils/config/config_manager.py
# -*- coding: utf-8 -*-
"""
Модуль для управління конфігурацією з покращеною обробкою помилок.
"""

import yaml
import logging
from pathlib import Path
from typing import Dict, Any, Optional

# Імпортуємо систему обробки помилок
from utils.errors import (
    ConfigError,
    YAMLParsingError,
    ConfigKeyError,
    config_context,
    handle_config_errors,
    create_config_missing_key_error
)

logger = logging.getLogger(__name__)


@handle_config_errors()
def load_config(config_file: str) -> Dict[str, Any]:
    """
    Завантажує конфігурацію з YAML-файлу з покращеною обробкою помилок.

    Args:
        config_file (str): Шлях до YAML-файлу конфігурації.

    Returns:
        Dict[str, Any]: Словник з налаштуваннями.
        
    Raises:
        ConfigError: При помилках завантаження або парсингу конфігурації.
    """
    config_path = Path(config_file)
    
    with config_context(file_path=config_file, operation="loading"):
        # Перевіряємо існування файлу
        if not config_path.exists():
            raise ConfigError(
                f"Файл конфігурації не знайдено: {config_file}",
                file_path=config_file
            )
        
        # Завантажуємо та парсимо YAML
        with open(config_file, "r", encoding="utf-8") as f:
            try:
                config = yaml.safe_load(f)
            except yaml.YAMLError as e:
                raise YAMLParsingError(
                    f"Помилка парсингу YAML-файлу: {e}",
                    file_path=config_file,
                    yaml_error=e
                )
        
        # Валідуємо конфігурацію
        if not isinstance(config, dict):
            raise ConfigError(
                "Конфігурація повинна бути словником",
                file_path=config_file
            )
        
        logger.info(
            f"Конфігурацію успішно завантажено з '{config_file}' "
            f"({len(config)} параметрів)"
        )
        
        return config


def get_config_value(config: Dict[str, Any], key: str, 
                    default: Any = None, required: bool = False) -> Any:
    """
    Безпечно отримує значення з конфігурації.
    
    Args:
        config: Словник конфігурації
        key: Ключ для пошуку
        default: Значення за замовчуванням
        required: Чи є параметр обов'язковим
        
    Returns:
        Значення конфігурації або default
        
    Raises:
        ConfigKeyError: Якщо required=True і ключ не знайдено
    """
    if key in config:
        return config[key]
    
    if required:
        raise create_config_missing_key_error(
            config_key=key,
            available_keys=list(config.keys())
        )
    
    return default


def validate_config_structure(config: Dict[str, Any], 
                            required_keys: list = None,
                            optional_keys: list = None) -> bool:
    """
    Валідує структуру конфігурації.
    
    Args:
        config: Конфігурація для валідації
        required_keys: Список обов'язкових ключів
        optional_keys: Список опційних ключів
        
    Returns:
        True якщо валідація пройшла успішно
        
    Raises:
        ConfigKeyError: При відсутності обов'язкових ключів
        ValidationError: При невірній структурі
    """
    required_keys = required_keys or []
    
    # Перевіряємо наявність обов'язкових ключів
    missing_keys = [key for key in required_keys if key not in config]
    if missing_keys:
        raise ConfigKeyError(
            f"Відсутні обов'язкові ключі: {missing_keys}",
            config_key=missing_keys[0],  # Перший відсутній ключ
            available_keys=list(config.keys())
        )
    
    # Логуємо валідацію
    logger.info(f"Конфігурація валідна. Ключі: {list(config.keys())}")
    return True


class ConfigManager:
    """
    Менеджер конфігурації з кешуванням та валідацією.
    """
    
    def __init__(self):
        self._config_cache: Dict[str, Dict[str, Any]] = {}
        self.logger = logging.getLogger(self.__class__.__name__)
    
    def load_and_cache(self, config_file: str, 
                      cache_key: Optional[str] = None) -> Dict[str, Any]:
        """
        Завантажує конфігурацію з кешуванням.
        
        Args:
            config_file: Шлях до файлу конфігурації
            cache_key: Ключ для кешу (за замовчуванням - шлях до файлу)
            
        Returns:
            Словник конфігурації
        """
        cache_key = cache_key or config_file
        
        if cache_key in self._config_cache:
            self.logger.debug(f"Використовую кешовану конфігурацію: {cache_key}")
            return self._config_cache[cache_key]
        
        config = load_config(config_file)
        self._config_cache[cache_key] = config
        
        return config
    
    def clear_cache(self):
        """Очищає кеш конфігурацій."""
        self._config_cache.clear()
        self.logger.info("Кеш конфігурацій очищено")


# Глобальний екземпляр менеджера
config_manager = ConfigManager()


@handle_config_errors()
def load_project_config() -> Dict[str, Any]:
    """
    Завантажує основну конфігурацію проекту з валідацією.
    
    Returns:
        Валідна конфігурація проекту
    """
    from constants import CONFIG_DIR, CONFIG
    
    config_path = CONFIG_DIR / CONFIG
    config = load_config(str(config_path))
    
    # Валідуємо основні параметри
    required_keys = ["FLAG_DEBUG", "PDF_FILE_KADASTR_LIST"]
    validate_config_structure(config, required_keys=required_keys)
    
    return config