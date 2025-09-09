# --utils/errors/parser_errors.py--
# -*- coding: utf-8 -*-
"""
Універсальний модуль для визначення користувацьких класів винятків (помилок) 
для всіх парсерів системи обробки кадастрових даних.
"""


class ParserError(Exception):
    """
    Базовий клас для всіх користувацьких помилок у системі парсерів.
    """
    def __init__(self, message, file_path=None, details=None):
        super().__init__(message)
        self.file_path = file_path
        self.details = details or {}
    
    def __str__(self):
        msg = super().__str__()
        if self.file_path:
            msg += f" (Файл: {self.file_path})"
        if self.details:
            details_str = ", ".join(f"{k}: {v}" for k, v in self.details.items())
            msg += f" (Деталі: {details_str})"
        return msg


class ConfigError(ParserError):
    """
    Виняток для помилок, пов'язаних з конфігураційними файлами.
    Використовується в config_manager.py
    """
    def __init__(self, message, file_path=None, config_key=None, yaml_error=None):
        super().__init__(message, file_path)
        self.config_key = config_key
        self.yaml_error = yaml_error


class PDFError(ParserError):
    """
    Виняток для помилок, пов'язаних з обробкою PDF-файлів.
    Використовується в parser_list_kadastr_numbers.py
    """
    def __init__(self, message, file_path=None, page_number=None, table_index=None):
        super().__init__(message, file_path)
        self.page_number = page_number
        self.table_index = table_index


class DataExtractionError(ParserError):
    """
    Виняток для помилок, пов'язаних з витягуванням та обробкою даних.
    Універсальний для всіх парсерів.
    """
    def __init__(self, message, data_type=None, source_element=None, 
                 expected_format=None, actual_value=None):
        super().__init__(message)
        self.data_type = data_type
        self.source_element = source_element
        self.expected_format = expected_format
        self.actual_value = actual_value


class HTMLParsingError(ParserError):
    """
    Виняток для помилок парсингу HTML документів.
    Використовується в parser_explication.py
    """
    def __init__(self, message, file_path=None, element_selector=None, 
                 kadastral_number=None):
        super().__init__(message, file_path)
        self.element_selector = element_selector
        self.kadastral_number = kadastral_number


class TableNotFoundError(HTMLParsingError):
    """
    Виняток для випадків, коли не знайдено таблицю (HTML або PDF).
    """
    def __init__(self, message="Таблицю не знайдено", file_path=None, 
                 searched_selectors=None, table_type="HTML"):
        super().__init__(message, file_path)
        self.searched_selectors = searched_selectors or []
        self.table_type = table_type


class KadastralNumberError(ParserError):
    """
    Виняток для помилок з кадастровими номерами.
    Використовується в parser_list_kadastr_numbers.py та інших модулях.
    """
    def __init__(self, message, kadastral_number=None, format_expected=None, 
                 pattern_used=None, extraction_source=None):
        super().__init__(message)
        self.kadastral_number = kadastral_number
        self.format_expected = format_expected
        self.pattern_used = pattern_used
        self.extraction_source = extraction_source


class FileProcessingError(ParserError):
    """
    Виняток для загальних помилок обробки файлів.
    Універсальний для всіх типів файлів.
    """
    def __init__(self, message, file_path=None, operation=None, 
                 encoding=None, file_type=None):
        super().__init__(message, file_path)
        self.operation = operation  # "read", "write", "parse", "open", "save"
        self.encoding = encoding
        self.file_type = file_type  # "PDF", "HTML", "YAML", "TXT", etc.


class LoggingError(ParserError):
    """
    Виняток для помилок системи логування.
    Використовується в logger_config.py
    """
    def __init__(self, message, log_file=None, handler_type=None):
        super().__init__(message)
        self.log_file = log_file
        self.handler_type = handler_type


class ValidationError(ParserError):
    """
    Виняток для помилок валідації даних.
    Універсальний для всіх модулів.
    """
    def __init__(self, message, field_name=None, expected_type=None, 
                 actual_value=None, validation_rule=None):
        super().__init__(message)
        self.field_name = field_name
        self.expected_type = expected_type
        self.actual_value = actual_value
        self.validation_rule = validation_rule


class DataInconsistencyError(ParserError):
    """
    Виняток для випадків виявлення неузгодженості у даних.
    """
    def __init__(self, message, inconsistency_type=None, affected_records=None,
                 expected_count=None, actual_count=None):
        super().__init__(message)
        self.inconsistency_type = inconsistency_type
        self.affected_records = affected_records or []
        self.expected_count = expected_count
        self.actual_count = actual_count


# Спеціалізовані винятки для parser_explication.py

class AreaExtractionError(DataExtractionError):
    """
    Виняток для помилок витягування площі земельної ділянки.
    """
    def __init__(self, message="Не вдалося витягти загальну площу", 
                 raw_data=None, patterns_tried=None, kadastral_number=None):
        super().__init__(message, "area")
        self.raw_data = raw_data
        self.patterns_tried = patterns_tried or []
        self.kadastral_number = kadastral_number


class CategoryExtractionError(DataExtractionError):
    """
    Виняток для помилок витягування категорій земельних угідь.
    """
    def __init__(self, message="Не вдалося витягти категорії угідь", 
                 raw_data=None, categories_found=0, kadastral_number=None):
        super().__init__(message, "categories")
        self.raw_data = raw_data
        self.categories_found = categories_found
        self.kadastral_number = kadastral_number


class AreaMismatchError(ParserError):
    """
    Виняток для випадків невідповідності між загальною площею та сумою угідь.
    """
    def __init__(self, declared_area, parsed_area, difference, 
                 tolerance=0.0001, kadastral_number=None):
        message = (f"Невідповідність площ: заявлена {declared_area} га, "
                  f"розпарсена {parsed_area} га, різниця {difference} га")
        super().__init__(message)
        self.declared_area = declared_area
        self.parsed_area = parsed_area
        self.difference = difference
        self.tolerance = tolerance
        self.is_within_tolerance = difference <= tolerance
        self.kadastral_number = kadastral_number


class ExplicationFormatError(HTMLParsingError):
    """
    Виняток для помилок формату таблиць експлікації.
    """
    def __init__(self, message="Невідомий формат таблиці експлікації", 
                 file_path=None, table_structure=None, kadastral_number=None):
        super().__init__(message, file_path, kadastral_number=kadastral_number)
        self.table_structure = table_structure


class LandKeywordsError(ConfigError):
    """
    Виняток для помилок завантаження ключових слів земельних угідь.
    """
    def __init__(self, message="Помилка завантаження ключових слів", 
                 missing_files=None, corrupted_files=None):
        super().__init__(message)
        self.missing_files = missing_files or []
        self.corrupted_files = corrupted_files or []


# Спеціалізовані винятки для parser_list_kadastr_numbers.py

class PDFTableError(PDFError):
    """
    Виняток для помилок обробки таблиць у PDF.
    """
    def __init__(self, message="Помилка обробки таблиці PDF", 
                 file_path=None, page_number=None, table_count=0):
        super().__init__(message, file_path, page_number)
        self.table_count = table_count


class KadastralExtractionError(DataExtractionError):
    """
    Виняток для помилок витягування кадастрових номерів.
    """
    def __init__(self, message="Помилка витягування кадастрових номерів",
                 pattern=None, found_count=0, expected_format=None):
        super().__init__(message, "kadastral_numbers")
        self.pattern = pattern
        self.found_count = found_count
        self.expected_format = expected_format


# Винятки для config_manager.py

class YAMLParsingError(ConfigError):
    """
    Виняток для помилок парсингу YAML файлів.
    """
    def __init__(self, message="Помилка парсингу YAML", file_path=None, 
                 line_number=None, yaml_error=None):
        super().__init__(message, file_path, yaml_error=yaml_error)
        self.line_number = line_number


class ConfigKeyError(ConfigError):
    """
    Виняток для помилок відсутніх або невірних ключів конфігурації.
    """
    def __init__(self, message, config_key=None, available_keys=None, 
                 expected_type=None):
        super().__init__(message, config_key=config_key)
        self.available_keys = available_keys or []
        self.expected_type = expected_type


# Функції-помічники для створення винятків

def create_file_not_found_error(file_path, file_type=None, operation="read"):
    """Створює стандартну помилку відсутності файлу"""
    message = f"Файл не знайдено"
    if file_type:
        message += f" ({file_type})"
    
    return FileProcessingError(
        message=message,
        file_path=file_path,
        operation=operation,
        file_type=file_type
    )


def create_kadastral_format_error(kadastral_number, expected_pattern=r"^\d{10}:\d{2}:\d{3}:\d{4}$"):
    """Створює помилку невірного формату кадастрового номера"""
    return KadastralNumberError(
        f"Невірний формат кадастрового номера: '{kadastral_number}'",
        kadastral_number=kadastral_number,
        format_expected=expected_pattern
    )


def create_pdf_page_error(file_path, page_number, original_error):
    """Створює помилку обробки сторінки PDF"""
    return PDFError(
        f"Помилка при обробці сторінки {page_number}: {original_error}",
        file_path=file_path,
        page_number=page_number
    )


def create_config_missing_key_error(config_key, config_file=None, available_keys=None):
    """Створює помилку відсутнього ключа конфігурації"""
    message = f"Відсутній обов'язковий ключ конфігурації: '{config_key}'"
    if available_keys:
        message += f". Доступні ключі: {available_keys}"
    
    return ConfigKeyError(
        message=message,
        config_key=config_key,
        file_path=config_file,
        available_keys=available_keys
    )


def create_table_not_found_error(file_path=None, selectors_tried=None, file_type="HTML"):
    """Створює стандартну помилку відсутності таблиці"""
    message = f"У {file_type} документі не знайдено жодної таблиці"
    
    return TableNotFoundError(
        message=message,
        file_path=file_path,
        searched_selectors=selectors_tried,
        table_type=file_type
    )


def create_area_mismatch_error(declared, parsed, tolerance=0.0001, kadastral_number=None):
    """Створює помилку невідповідності площ"""
    difference = abs(declared - parsed)
    return AreaMismatchError(
        declared_area=declared,
        parsed_area=parsed,
        difference=difference,
        tolerance=tolerance,
        kadastral_number=kadastral_number
    )


def create_data_extraction_error(data_type, expected_format, actual_value, operation=None):
    """Створює загальну помилку витягування даних"""
    message = f"Помилка витягування даних типу '{data_type}'"
    if operation:
        message += f" при операції '{operation}'"
    
    return DataExtractionError(
        message=message,
        data_type=data_type,
        expected_format=expected_format,
        actual_value=actual_value
    )


def create_validation_error(field, expected, actual, rule=None):
    """Створює помилку валідації"""
    message = f"Невірне значення поля '{field}': очікувалося {expected}, отримано {actual}"
    if rule:
        message += f" (правило: {rule})"
    
    return ValidationError(
        message=message,
        field_name=field,
        expected_type=expected,
        actual_value=actual,
        validation_rule=rule
    )

class GeoJSONCreatorError(ParserError):
    """
    Виняток для помилок створення GeoJSON файлів.
    Використовується в geojson_creator.py
    """
    def __init__(self, message, geometry_data=None, area_data=None, 
                 cadastral_data=None, output_format="GeoJSON", **kwargs):
        super().__init__(message, **kwargs)
        self.geometry_data = geometry_data
        self.area_data = area_data
        self.cadastral_data = cadastral_data
        self.output_format = output_format


class GeoJSONValidationError(GeoJSONCreatorError):
    """
    Виняток для помилок валідації даних при створенні GeoJSON.
    """
    def __init__(self, message="Помилка валідації GeoJSON даних", 
                 validation_type=None, invalid_field=None, **kwargs):
        super().__init__(message, **kwargs)
        self.validation_type = validation_type  # "geometry", "area", "cadastral"
        self.invalid_field = invalid_field


class GeoJSONGeometryError(GeoJSONValidationError):
    """
    Виняток для помилок геометричних даних.
    """
    def __init__(self, message="Помилка геометричних даних", 
                 geometry_type=None, coordinates_error=None, **kwargs):
        super().__init__(message, validation_type="geometry", **kwargs)
        self.geometry_type = geometry_type
        self.coordinates_error = coordinates_error


class GeoJSONAreaError(GeoJSONValidationError):
    """
    Виняток для помилок даних про площі.
    """
    def __init__(self, message="Помилка даних про площі", 
                 area_value=None, categories_count=None, **kwargs):
        super().__init__(message, validation_type="area", **kwargs)
        self.area_value = area_value
        self.categories_count = categories_count


class GeoJSONBatchError(GeoJSONCreatorError):
    """
    Виняток для помилок пакетної обробки GeoJSON файлів.
    """
    def __init__(self, message="Помилка пакетної обробки", 
                 failed_items=None, successful_count=0, total_count=0, **kwargs):
        super().__init__(message, **kwargs)
        self.failed_items = failed_items or []
        self.successful_count = successful_count
        self.total_count = total_count


# Функції-помічники для створення GeoJSON помилок

def create_geojson_geometry_error(geometry_type, coordinates, error_details=None):
    """Створює помилку невірних геометричних даних"""
    message = f"Невірні геометричні дані для типу '{geometry_type}'"
    if error_details:
        message += f": {error_details}"
    
    return GeoJSONGeometryError(
        message=message,
        geometry_type=geometry_type,
        coordinates_error=coordinates,
        geometry_data={"type": geometry_type, "coordinates": coordinates}
    )


def create_geojson_area_mismatch_error(declared_area, calculated_area, categories_count=0):
    """Створює помилку невідповідності площ у GeoJSON"""
    difference = abs(declared_area - calculated_area) if all([declared_area, calculated_area]) else None
    
    message = f"Невідповідність площ у GeoJSON: заявлена {declared_area} га, розрахована {calculated_area} га"
    if difference:
        message += f", різниця {difference} га"
    
    return GeoJSONAreaError(
        message=message,
        area_value={"declared": declared_area, "calculated": calculated_area, "difference": difference},
        categories_count=categories_count
    )


def create_geojson_validation_error(data_type, field_name, expected_value, actual_value):
    """Створює загальну помилку валідації GeoJSON"""
    message = f"Помилка валідації {data_type}: поле '{field_name}' очікує {expected_value}, отримано {actual_value}"
    
    return GeoJSONValidationError(
        message=message,
        validation_type=data_type,
        invalid_field=field_name,
        expected_value=expected_value,
        actual_value=actual_value
    )


def create_geojson_batch_error(failed_configs, successful_count, total_count):
    """Створює помилку пакетної обробки GeoJSON"""
    message = f"Пакетна обробка GeoJSON завершена з помилками: {successful_count}/{total_count} успішно"
    
    return GeoJSONBatchError(
        message=message,
        failed_items=failed_configs,
        successful_count=successful_count,
        total_count=total_count
    )