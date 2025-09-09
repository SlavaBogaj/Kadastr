# --utils/errors/__init__.py
# -- coding: utf-8 --
"""
Модуль для обробки помилок парсерів
"""

from .parser_errors import (
    ParserError,
    ConfigError,
    PDFError,
    DataExtractionError,
    HTMLParsingError,
    TableNotFoundError,
    KadastralNumberError,
    FileProcessingError,
    LoggingError,
    ValidationError,
    DataInconsistencyError,
    AreaExtractionError,
    CategoryExtractionError,
    AreaMismatchError,
    ExplicationFormatError,
    LandKeywordsError,
    PDFTableError,
    KadastralExtractionError,
    YAMLParsingError,
    ConfigKeyError,
    GeoJSONCreatorError,
    GeoJSONValidationError,
    GeoJSONGeometryError,
    GeoJSONAreaError,
    GeoJSONBatchError,
    # Функції-помічники
    create_file_not_found_error,
    create_kadastral_format_error,
    create_pdf_page_error,
    create_config_missing_key_error,
    create_table_not_found_error,
    create_area_mismatch_error,
    create_data_extraction_error,
    create_validation_error,
    create_geojson_geometry_error,
    create_geojson_area_mismatch_error,
    create_geojson_validation_error,
    create_geojson_batch_error
)

from .parser_error_handler import (
    UniversalParserErrorHandler,
    UniversalErrorContext,
    ErrorRecoveryMixin,
    default_error_handler,
    # Декоратори
    handle_parser_errors,
    handle_pdf_errors,
    handle_html_errors,
    handle_config_errors,
    handle_kadastral_errors,
    # Контекстні менеджери
    error_context,
    pdf_context,
    html_context,
    config_context,
    PDFErrorContext,
    HTMLErrorContext,
    ConfigErrorContext,
    # Утилітарні функції
    safe_execute,
    validate_and_handle
)

# Експортуємо все для зручності
__all__ = [
    # Базові класи помилок
    'ParserError',
    'ConfigError',
    'PDFError',
    'DataExtractionError',
    'HTMLParsingError',
    'FileProcessingError',

    # GeoJSON помилки
    'GeoJSONCreatorError',
    'GeoJSONValidationError', 
    'GeoJSONGeometryError',
    'GeoJSONAreaError',
    'GeoJSONBatchError',
    
    # Спеціалізовані помилки
    'KadastralNumberError',
    'KadastralExtractionError',
    'AreaExtractionError',
    'CategoryExtractionError',
    'AreaMismatchError',
    'TableNotFoundError',
    
    # Обробник помилок
    'UniversalParserErrorHandler',
    'default_error_handler',
    
    # Декоратори
    'handle_parser_errors',
    'handle_pdf_errors',
    'handle_html_errors',
    'handle_config_errors',
    'handle_kadastral_errors',
    
    # Контекстні менеджери
    'error_context',
    'pdf_context',
    'html_context',
    'config_context',
    
    # Утилітарні функції
    'safe_execute',
    'validate_and_handle',
]