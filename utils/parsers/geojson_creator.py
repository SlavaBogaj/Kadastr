# utils/parsers/geojson_creator.py
# -*- coding: utf-8 -*-
"""
Модуль для створення GeoJSON файлів з трьох типів JSON даних:
1. Геометрія (координати)
2. Дані про площу та категорії
3. Кадастрова інформація

Інтегрується з системою обробки помилок проекту.
Обробляє архівні земельні ділянки без координат.
"""

import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Union
from decimal import Decimal

# Імпортуємо тільки simplejson і використовуємо його як основний модуль json
import simplejson as json

# Імпортуємо систему обробки помилок
from utils.errors import (
    ParserError,
    FileProcessingError,
    ValidationError,
    GeoJSONAreaError,
    handle_parser_errors,
    error_context,
    validate_and_handle
)

logger = logging.getLogger(__name__)


class GeoJSONCreatorError(ParserError):
    """Спеціалізована помилка для створення GeoJSON"""
    def __init__(self, message, geometry_data=None, explicaton_data=None, 
                 cadastral_data=None, **kwargs):
        super().__init__(message, **kwargs)
        self.geometry_data = geometry_data
        self.explicaton_data = explicaton_data
        self.cadastral_data = cadastral_data


class GeoJSONCreator:
    """
    Клас для створення GeoJSON файлів з кадастрових даних.
    Інтегрований з системою обробки помилок проекту.
    Обробляє архівні земельні ділянки без координат.
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None, precision: int = None):
        # Параметр precision більше не потрібен, оскільки simplejson автоматично
        # зберігає повну точність.
        self.precision = precision
        self.logger = logger or logging.getLogger(self.__class__.__name__)
    
    def _check_archive_status(self, cadastral_data: Dict[str, Any]) -> bool:
        """Перевіряє чи земельна ділянка знаходиться в архіві."""
        return cadastral_data.get("Земельна ділянка знаходиться в архіві", False)
    
    @handle_parser_errors(parser_type='geojson_creator')
    def load_json_file(self, file_path: Path, file_description: str = "JSON") -> Optional[Dict[str, Any]]:
        """
        Безпечне завантаження JSON файлу з обробкою помилок.
        Використовує simplejson для збереження точності.
        """
        with error_context(file_path=str(file_path), operation="loading", parser_type="json"):
            if not file_path.exists():
                self.logger.warning(f"{file_description} файл не існує: {file_path}")
                return None
            
            with open(file_path, 'r', encoding='utf-8') as f:
                # Використовуємо parse_float=str, щоб зберегти числа як рядки
                data = json.load(f, parse_float=Decimal)
                
            self.logger.debug(f"{file_description} файл успішно завантажено: {file_path}")
            return data
    
    def validate_geometry_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Валідація даних геометрії"""
        required_fields = ["type", "coordinates"]
        
        for field in required_fields:
            validate_and_handle(
                lambda x: field in x,
                data,
                f"Відсутнє поле '{field}' в даних геометрії",
                ValidationError,
                field_name=field,
                expected_type="geometry_field"
            )
        
        # Перевіряємо тип геометрії
        valid_types = ["Point", "LineString", "Polygon", "MultiPoint", 
                      "MultiLineString", "MultiPolygon", "GeometryCollection"]
        
        validate_and_handle(
            lambda x: x["type"] in valid_types,
            data,
            f"Невідомий тип геометрії: {data['type']}",
            ValidationError,
            field_name="type",
            expected_type=valid_types,
            actual_value=data["type"]
        )
        
        return data
    
    def validate_explicaton_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Валідація даних про площу"""
        required_fields = ["total_area", "categories"]
        
        for field in required_fields:
            if field not in data:
                raise GeoJSONAreaError(
                    f"Відсутнє поле '{field}' в даних про площу",
                    invalid_field=field
                )
        
        # Перевіряємо що total_area - число (або рядок, оскільки ми його так завантажили)
        if not isinstance(data["total_area"], (int, float, str, Decimal)):
            raise GeoJSONAreaError(
                f"Поле 'total_area' повинно бути числом або рядком, отримано {type(data['total_area']).__name__}",
                area_value=data["total_area"],
                invalid_field="total_area"
            )
        
        # Перевіряємо що categories - список
        if not isinstance(data["categories"], list):
            raise GeoJSONAreaError(
                f"Поле 'categories' повинно бути списком, отримано {type(data['categories']).__name__}",
                categories_count=0,
                invalid_field="categories"
            )
        
        return data
    
    def validate_cadastral_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Валідація кадастрових даних"""
        # Основні розділи, які очікуємо в кадастрових даних
        expected_sections = [
            "Відомості про земельну ділянку",
            "Відомості про державну реєстрацію земельної ділянки"
        ]
        
        for section in expected_sections:
            if section not in data:
                self.logger.warning(f"Відсутній розділ '{section}' в кадастрових даних")
        
        return data
    
    @handle_parser_errors(parser_type='geojson_creator')
    def create_geojson_from_files(self, 
                                 geometry_file: Union[str, Path],
                                 area_file: Union[str, Path], 
                                 cadastral_file: Union[str, Path],
                                 output_file: Union[str, Path]) -> bool:
        """
        Створює GeoJSON з трьох окремих файлів.
        Обробляє випадки коли ділянка знаходиться в архіві.
        """
        geometry_file = Path(geometry_file)
        area_file = Path(area_file)
        cadastral_file = Path(cadastral_file)
        output_file = Path(output_file)
        
        self.logger.info("Починаємо створення GeoJSON з файлів:")
        self.logger.info(f"  - Геометрія: {geometry_file}")
        self.logger.info(f"  - Площа: {area_file}")
        self.logger.info(f"  - Кадастр: {cadastral_file}")
        
        # Завантажуємо кадастрові дані першими для перевірки архівного статусу
        cadastral_data = self.load_json_file(cadastral_file, "Кадастр")
        if not cadastral_data:
            raise FileProcessingError(
                "Не вдалося завантажити кадастровий файл",
                operation="loading_cadastral_file"
            )
        
        # Перевіряємо архівний статус
        is_archived = self._check_archive_status(cadastral_data)
        
        if is_archived:
            self.logger.info("⚠️  Земельна ділянка знаходиться в архіві - створюємо GeoJSON без координат")
            # Завантажуємо тільки дані про площу
            explicaton_data = self.load_json_file(area_file, "Площа")
            if not explicaton_data:
                raise FileProcessingError(
                    "Не вдалося завантажити файл з даними про площу",
                    operation="loading_area_file"
                )
            return self.create_geojson_without_coordinates(explicaton_data, cadastral_data, output_file)
        else:
            # Стандартна обробка з координатами
            geometry_data = self.load_json_file(geometry_file, "Геометрія")
            explicaton_data = self.load_json_file(area_file, "Площа")
            
            if not all([geometry_data, explicaton_data]):
                missing_files = []
                if not geometry_data:
                    missing_files.append("геометрія")
                if not explicaton_data:
                    missing_files.append("площа")
                    
                raise FileProcessingError(
                    f"Не вдалося завантажити файли: {', '.join(missing_files)}",
                    operation="loading_json_files"
                )
            
            return self.create_geojson(geometry_data, explicaton_data, cadastral_data, output_file)
    
    @handle_parser_errors(parser_type='geojson_creator')
    def create_geojson_from_data(self,
                               geometry_data: Dict[str, Any],
                               explicaton_data: Dict[str, Any],
                               cadastral_data: Dict[str, Any],
                               output_file: Union[str, Path]) -> bool:
        """
        Створює GeoJSON з даних у пам'яті.
        Обробляє випадки коли ділянка знаходиться в архіві.
        """
        is_archived = self._check_archive_status(cadastral_data)
        
        if is_archived:
            self.logger.info("⚠️  Земельна ділянка знаходиться в архіві - створюємо GeoJSON без координат")
            return self.create_geojson_without_coordinates(explicaton_data, cadastral_data, output_file)
        else:
            return self.create_geojson(geometry_data, explicaton_data, cadastral_data, output_file)
    
    @handle_parser_errors(parser_type='geojson_creator')
    def create_geojson_without_coordinates(self,
                                         explicaton_data: Dict[str, Any],
                                         cadastral_data: Dict[str, Any],
                                         output_file: Union[str, Path]) -> bool:
        """
        Створює GeoJSON без геометричних даних для архівних ділянок.
        """
        output_file = Path(output_file)
        
        with error_context(file_path=str(output_file), operation="creating_geojson_archived", 
                          parser_type="geojson_creator"):
            
            # Валідуємо дані (геометрію не валідуємо)
            self.logger.debug("Валідація вхідних даних для архівної ділянки...")
            explicaton_data = self.validate_explicaton_data(explicaton_data)
            cadastral_data = self.validate_cadastral_data(cadastral_data)
            
            # Створюємо GeoJSON без геометрії
            geojson = {
                "type": "FeatureCollection",
                "features": [{
                    "type": "Feature",
                    "geometry": None,  # Відсутня геометрія для архівних ділянок
                    "properties": {
                        "archived": True,  # Позначка що ділянка в архіві
                        "archive_reason": "Земельна ділянка знаходиться в архіві"
                    }
                }]
            }
            
            # Додаємо метадані
            self._add_metadata_to_geojson(geojson)
            
            # Додаємо дані
            geojson["features"][0]["properties"]["cadastral_info"] = cadastral_data
            geojson["features"][0]["properties"]["explication"] = explicaton_data["categories"]
            
            # Створюємо директорію якщо не існує
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Зберігаємо файл
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(geojson, f, ensure_ascii=False, indent=2)
            
            self.logger.info(f"✅ GeoJSON файл для архівної ділянки успішно створено: {output_file}")
            
            # Логуємо статистику
            self._log_archived_geojson_statistics(geojson, output_file)
            
            return True
    
    @handle_parser_errors(parser_type='geojson_creator')
    def create_geojson(self,
                    geometry_data: Dict[str, Any],
                    explicaton_data: Dict[str, Any],
                    cadastral_data: Dict[str, Any],
                    output_file: Union[str, Path]) -> bool:
        """
        Основна функція створення GeoJSON.
        """
        output_file = Path(output_file)
        
        with error_context(file_path=str(output_file), operation="creating_geojson", 
                        parser_type="geojson_creator"):
            
            # Валідуємо вхідні дані
            self.logger.debug("Валідація вхідних даних...")
            geometry_data = self.validate_geometry_data(geometry_data)
            explicaton_data = self.validate_explicaton_data(explicaton_data)
            cadastral_data = self.validate_cadastral_data(cadastral_data)
            
            # Створюємо базову структуру GeoJSON
            geojson = {
                "type": "FeatureCollection",
                "features": [{
                    "type": "Feature",
                    "geometry": {
                        "type": geometry_data["type"],
                        "coordinates": geometry_data["coordinates"]
                    },
                    "properties": {}
                }]
            }
            
            # Додаємо метадані
            self._add_metadata_to_geojson(geojson)
            
            # Додаємо координатну систему
            if "properties" in geometry_data and "coordSys" in geometry_data["properties"]:
                geojson["features"][0]["properties"]["coordSys"] = geometry_data["properties"]["coordSys"]
            
            # Додаємо кадастрові дані та експлікацію
            geojson["features"][0]["properties"]["cadastral_info"] = cadastral_data
            geojson["features"][0]["properties"]["explication"] = explicaton_data["categories"]
            
            # Створюємо директорію якщо не існує
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Зберігаємо файл, використовуючи simplejson для збереження повної точності
            with open(output_file, 'w', encoding='utf-8') as f:
                # Для запису Decimal об'єктів у JSON використовуємо спеціальний енкодер
                class DecimalEncoder(json.JSONEncoder):
                    def default(self, obj):
                        if isinstance(obj, Decimal):
                            return float(obj)
                        return super(DecimalEncoder, self).default(obj)
                
                json.dump(
                    geojson,
                    f,
                    ensure_ascii=False,
                    indent=2,
                    cls=DecimalEncoder
                )
            
            self.logger.info(f"✅ GeoJSON файл успішно створено: {output_file}")
            
            # Логуємо статистику
            self._log_geojson_statistics(geojson, output_file)
            
            return True
    
    def _add_metadata_to_geojson(self, geojson: Dict[str, Any]):
        """Додає метадані до GeoJSON"""
        from datetime import datetime
        
        metadata = {
            "created_at": datetime.now().isoformat(),
            "created_by": "GeoJSON Creator",
            "version": "1.0"
        }
        
        geojson["metadata"] = metadata
    
    def _log_archived_geojson_statistics(self, geojson: Dict[str, Any], output_file: Path):
        """Логує статистику створеного GeoJSON для архівних ділянок"""
        feature = geojson["features"][0]
        properties = feature["properties"]
        
        self.logger.info(f"📊 Статистика GeoJSON файлу для архівної ділянки {output_file.name}:")
        self.logger.info(f"  - Статус: Архівна ділянка (без координат)")
        self.logger.info(f"  - Кількість категорій: {len(properties.get('explication', []))}")
        
        # Виводимо кадастровий номер якщо є
        cadastral_info = properties.get('cadastral_info', {})
        land_info = cadastral_info.get('Відомості про земельну ділянку', {})
        cadastral_number = land_info.get('Кадастровий номер', 'Не вказано')
        self.logger.info(f"  - Кадастровий номер: {cadastral_number}")
    
    def _log_geojson_statistics(self, geojson: Dict[str, Any], output_file: Path):
        """Логує статистику створеного GeoJSON"""
        feature = geojson["features"][0]
        properties = feature["properties"]
        
        # Перевіряємо чи це архівна ділянка
        if properties.get('archived', False):
            return self._log_archived_geojson_statistics(geojson, output_file)
        
        # Стандартне логування для звичайних ділянок
        self.logger.info(f"📊 Статистика GeoJSON файлу {output_file.name}:")
        self.logger.info(f"  - Тип геометрії: {feature['geometry']['type']}")
        self.logger.info(f"  - Координатна система: {properties.get('coordSys', 'Не вказано')}")
        self.logger.info(f"  - Загальна площа: {properties.get('total_area', 'Не вказано')} га")
        self.logger.info(f"  - Кількість категорій: {len(properties.get('explication', []))}")
        
        if "statistics" in geojson:
            stats = geojson["statistics"]
            if "area_difference" in stats:
                self.logger.info(f"  - Різниця площ: {stats['area_difference']} га")
    
    @handle_parser_errors(parser_type='geojson_creator')
    def batch_create_geojson(self, data_configs: List[Dict[str, Any]]) -> Dict[str, bool]:
        """
        Пакетне створення GeoJSON файлів.
        
        Args:
            data_configs: Список конфігурацій, кожна з яких містить:
                - geometry_file або geometry_data (може бути None для архівних)
                - area_file або explicaton_data  
                - cadastral_file або cadastral_data
                - output_file
                
        Returns:
            Словник з результатами {output_file: success_status}
        """
        results = {}
        
        self.logger.info(f"Початок пакетного створення {len(data_configs)} GeoJSON файлів")
        
        for i, config in enumerate(data_configs, 1):
            try:
                output_file = config["output_file"]
                self.logger.info(f"Обробка {i}/{len(data_configs)}: {output_file}")
                
                # Визначаємо спосіб завантаження даних
                if all(key in config for key in ["geometry_file", "area_file", "cadastral_file"]):
                    # Завантаження з файлів
                    success = self.create_geojson_from_files(
                        config["geometry_file"],
                        config["area_file"],
                        config["cadastral_file"],
                        output_file
                    )
                elif all(key in config for key in ["explicaton_data", "cadastral_data"]):
                    # Використання даних з пам'яті (geometry_data може бути None)
                    geometry_data = config.get("geometry_data", None)
                    success = self.create_geojson_from_data(
                        geometry_data,
                        config["explicaton_data"],
                        config["cadastral_data"],
                        output_file
                    )
                else:
                    raise GeoJSONCreatorError(
                        "Неправильна конфігурація: потрібні або файли, або дані",
                        details=config
                    )
                
                results[output_file] = success
                
            except Exception as e:
                self.logger.error(f"❌ Помилка при створенні {config.get('output_file', 'невідомий')}: {e}")
                results[config.get('output_file', f'config_{i}')] = False
        
        successful = sum(1 for success in results.values() if success)
        self.logger.info(f"Пакетне створення завершено: {successful}/{len(data_configs)} успішно")
        
        return results