# --utils/errors/parser_error_handler.py--
# -*- coding: utf-8 -*-
"""
Універсальний модуль для обробки та управління помилками всіх парсерів 
системи обробки кадастрових даних.
Містить декоратори, контекстні менеджери та утиліти для роботи з винятками.
"""

import logging
import functools
import yaml
from typing import Optional, Type, Any, Callable, Union
from contextlib import contextmanager
from pathlib import Path

from .parser_errors import (
    ParserError, 
    FileProcessingError, 
    DataExtractionError,
    HTMLParsingError,
    ValidationError,
    PDFError,
    ConfigError,
    YAMLParsingError,
    KadastralExtractionError
)


class UniversalParserErrorHandler:
    """
    Універсальний обробник помилок для всіх парсерів системи.
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None, 
                 default_reraise_as: Type[ParserError] = ParserError):
        self.logger = logger or logging.getLogger(__name__)
        self.default_reraise_as = default_reraise_as
        
        # Мапінг стандартних помилок на наші класи
        self.error_mapping = {
            FileNotFoundError: self._handle_file_not_found,
            PermissionError: self._handle_permission_error,
            UnicodeDecodeError: self._handle_encoding_error,
            ValueError: self._handle_value_error,
            KeyError: self._handle_key_error,
            AttributeError: self._handle_attribute_error,
            TypeError: self._handle_type_error,
            IOError: self._handle_io_error,
            OSError: self._handle_os_error,
            yaml.YAMLError: self._handle_yaml_error,
            # Помилки PyMuPDF
            RuntimeError: self._handle_runtime_error,
        }
    
    def _handle_file_not_found(self, exc: FileNotFoundError, 
                              context: dict) -> FileProcessingError:
        """Обробляє помилки відсутності файлів"""
        file_path = context.get('file_path')
        if not file_path and hasattr(exc, 'filename'):
            file_path = exc.filename
        
        file_type = self._determine_file_type(file_path)
        
        return FileProcessingError(
            f"Файл не знайдено: {exc}",
            file_path=file_path,
            operation=context.get('operation', 'read'),
            file_type=file_type
        )
    
    def _handle_permission_error(self, exc: PermissionError, 
                                context: dict) -> FileProcessingError:
        """Обробляє помилки прав доступу"""
        return FileProcessingError(
            f"Немає прав доступу: {exc}",
            file_path=context.get('file_path'),
            operation=context.get('operation', 'access'),
            file_type=self._determine_file_type(context.get('file_path'))
        )
    
    def _handle_encoding_error(self, exc: UnicodeDecodeError, 
                              context: dict) -> FileProcessingError:
        """Обробляє помилки кодування"""
        return FileProcessingError(
            f"Помилка кодування файлу: {exc}",
            file_path=context.get('file_path'),
            encoding=exc.encoding,
            operation="decode",
            file_type=self._determine_file_type(context.get('file_path'))
        )
    
    def _handle_value_error(self, exc: ValueError, 
                           context: dict) -> DataExtractionError:
        """Обробляє помилки значень"""
        # Спеціальна обробка для різних модулів
        parser_type = context.get('parser_type', 'unknown')
        
        if parser_type == 'kadastral':
            return KadastralExtractionError(
                f"Помилка витягування кадастрового номера: {exc}",
                pattern=context.get('pattern'),
                found_count=context.get('found_count', 0)
            )
        
        return DataExtractionError(
            f"Помилка обробки значення: {exc}",
            data_type=context.get('data_type'),
            expected_format=context.get('expected_format'),
            actual_value=context.get('actual_value')
        )
    
    def _handle_key_error(self, exc: KeyError, 
                         context: dict) -> DataExtractionError:
        """Обробляє помилки відсутності ключів"""
        return DataExtractionError(
            f"Відсутній обов'язковий ключ: {exc}",
            data_type="key_access",
            source_element=context.get('source_element')
        )
    
    def _handle_attribute_error(self, exc: AttributeError, 
                               context: dict) -> HTMLParsingError:
        """Обробляє помилки відсутності атрибутів"""
        return HTMLParsingError(
            f"Помилка доступу до атрибуту: {exc}",
            file_path=context.get('file_path'),
            element_selector=context.get('element_selector'),
            kadastral_number=context.get('kadastral_number')
        )
    
    def _handle_type_error(self, exc: TypeError, 
                          context: dict) -> ValidationError:
        """Обробляє помилки типів"""
        return ValidationError(
            f"Помилка типу даних: {exc}",
            field_name=context.get('field_name'),
            expected_type=context.get('expected_type'),
            actual_value=context.get('actual_value')
        )
    
    def _handle_io_error(self, exc: IOError, 
                        context: dict) -> FileProcessingError:
        """Обробляє помилки вводу/виводу"""
        return FileProcessingError(
            f"Помилка вводу/виводу: {exc}",
            file_path=context.get('file_path'),
            operation=context.get('operation', 'io'),
            file_type=self._determine_file_type(context.get('file_path'))
        )
    
    def _handle_os_error(self, exc: OSError, 
                        context: dict) -> FileProcessingError:
        """Обробляє системні помилки"""
        return FileProcessingError(
            f"Системна помилка: {exc}",
            file_path=context.get('file_path'),
            operation=context.get('operation', 'system'),
            file_type=self._determine_file_type(context.get('file_path'))
        )
    
    def _handle_yaml_error(self, exc: yaml.YAMLError, 
                          context: dict) -> YAMLParsingError:
        """Обробляє помилки YAML"""
        line_number = None
        if hasattr(exc, 'problem_mark') and exc.problem_mark:
            line_number = exc.problem_mark.line + 1
        
        return YAMLParsingError(
            f"Помилка парсингу YAML: {exc}",
            file_path=context.get('file_path'),
            line_number=line_number,
            yaml_error=exc
        )
    
    def _handle_runtime_error(self, exc: RuntimeError, 
                             context: dict) -> Union[PDFError, ParserError]:
        """Обробляє runtime помилки (часто від PyMuPDF)"""
        error_msg = str(exc).lower()
        
        # Перевіряємо чи це помилка PDF
        if any(keyword in error_msg for keyword in ['pdf', 'document', 'page', 'mupdf']):
            return PDFError(
                f"Помилка обробки PDF: {exc}",
                file_path=context.get('file_path'),
                page_number=context.get('page_number')
            )
        
        return self.default_reraise_as(
            f"Runtime помилка: {exc}",
            file_path=context.get('file_path'),
            details=context
        )
    
    def _determine_file_type(self, file_path: Optional[str]) -> Optional[str]:
        """Визначає тип файлу за розширенням"""
        if not file_path:
            return None
        
        path = Path(file_path)
        suffix = path.suffix.lower()
        
        type_mapping = {
            '.pdf': 'PDF',
            '.html': 'HTML',
            '.htm': 'HTML',
            '.yaml': 'YAML',
            '.yml': 'YAML',
            '.txt': 'TXT',
            '.log': 'LOG',
            '.json': 'JSON',
            '.csv': 'CSV'
        }
        
        return type_mapping.get(suffix, 'UNKNOWN')
    
    def handle_exception(self, exc: Exception, 
                        context: Optional[dict] = None,
                        reraise_as: Optional[Type[ParserError]] = None) -> ParserError:
        """
        Перетворює стандартну помилку на помилку парсера.
        
        Args:
            exc: Оригінальна помилка
            context: Контекст помилки (файл, операція, тощо)
            reraise_as: Клас винятку для перетворення
            
        Returns:
            Відповідна помилка парсера
        """
        if isinstance(exc, ParserError):
            return exc
        
        context = context or {}
        exc_type = type(exc)
        
        # Спробуємо знайти спеціальний обробник
        if exc_type in self.error_mapping:
            return self.error_mapping[exc_type](exc, context)
        
        # Перевіряємо батьківські класи
        for error_type, handler in self.error_mapping.items():
            if isinstance(exc, error_type):
                return handler(exc, context)
        
        # Використовуємо загальний обробник
        error_class = reraise_as or self.default_reraise_as
        return error_class(
            f"Неочікувана помилка: {exc}",
            file_path=context.get('file_path'),
            details=context
        )
    
    def log_error(self, error: Exception, context: Optional[dict] = None, 
                  level: int = logging.ERROR):
        """Логує помилку з контекстом"""
        context = context or {}
        
        if isinstance(error, ParserError):
            self.logger.log(level, f"Помилка парсера: {error}")
            if hasattr(error, 'details') and error.details:
                self.logger.debug(f"Деталі помилки: {error.details}")
        else:
            self.logger.log(level, f"Системна помилка: {error}")
        
        if context:
            self.logger.debug(f"Контекст помилки: {context}")


# Глобальний екземпляр обробника помилок
default_error_handler = UniversalParserErrorHandler()


def handle_parser_errors(reraise_as: Optional[Type[ParserError]] = None,
                        context: Optional[dict] = None,
                        logger: Optional[logging.Logger] = None,
                        suppress_parser_errors: bool = False,
                        parser_type: Optional[str] = None):
    """
    Універсальний декоратор для автоматичної обробки помилок парсера.
    
    Args:
        reraise_as: Клас винятку для перетворення помилок
        context: Додатковий контекст для помилок
        logger: Логгер для запису помилок
        suppress_parser_errors: Чи пропускати ParserError без перетворення
        parser_type: Тип парсера ('kadastral', 'explication', 'config', тощо)
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            handler = UniversalParserErrorHandler(logger) if logger else default_error_handler
            func_context = context or {}
            
            # Додаємо інформацію про функцію та парсер
            func_context.update({
                'function': func.__name__,
                'module': func.__module__,
                'parser_type': parser_type
            })
            
            try:
                return func(*args, **kwargs)
            except ParserError as e:
                if suppress_parser_errors:
                    raise
                handler.log_error(e, func_context)
                raise
            except Exception as e:
                parser_error = handler.handle_exception(e, func_context, reraise_as)
                handler.log_error(parser_error, func_context)
                raise parser_error from e
        
        return wrapper
    return decorator


class UniversalErrorContext:
    """
    Універсальний контекстний менеджер для централізованої обробки помилок парсера.
    """
    
    def __init__(self, file_path: Optional[str] = None, 
                 operation: Optional[str] = None,
                 logger: Optional[logging.Logger] = None,
                 reraise_as: Optional[Type[ParserError]] = None,
                 parser_type: Optional[str] = None,
                 kadastral_number: Optional[str] = None,
                 suppress_parser_errors: bool = False,
                 **additional_context):
        self.context = {
            'file_path': file_path,
            'operation': operation,
            'parser_type': parser_type,
            'kadastral_number': kadastral_number,
            **additional_context
        }
        self.handler = UniversalParserErrorHandler(logger) if logger else default_error_handler
        self.reraise_as = reraise_as
        self.suppress_parser_errors = suppress_parser_errors
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            return False
        
        # Пропускаємо парсерські помилки без обробки, якщо вказано
        if self.suppress_parser_errors and issubclass(exc_type, ParserError):
            self.handler.log_error(exc_val, self.context)
            return False
        
        # Обробляємо всі інші помилки
        if not issubclass(exc_type, ParserError):
            parser_error = self.handler.handle_exception(
                exc_val, self.context, self.reraise_as
            )
            self.handler.log_error(parser_error, self.context)
            raise parser_error from exc_val
        
        # Логуємо парсерські помилки
        self.handler.log_error(exc_val, self.context)
        return False


@contextmanager
def error_context(file_path: Optional[str] = None,
                 operation: Optional[str] = None,
                 logger: Optional[logging.Logger] = None,
                 reraise_as: Optional[Type[ParserError]] = None,
                 parser_type: Optional[str] = None,
                 **context_kwargs):
    """
    Контекстний менеджер для швидкого створення контексту помилок.
    
    Usage:
        # For PDF parsing
        with error_context(file_path="test.pdf", operation="parsing", parser_type="kadastral"):
            # код парсингу PDF
            
        # For HTML parsing  
        with error_context(file_path="test.html", operation="parsing", 
                          parser_type="explication", kadastral_number="1234567890:01:001:0001"):
            # код парсингу HTML
            
        # For config loading
        with error_context(file_path="config.yaml", operation="loading", parser_type="config"):
            # код завантаження конфігурації
    """
    with UniversalErrorContext(
        file_path=file_path,
        operation=operation,
        logger=logger,
        reraise_as=reraise_as,
        parser_type=parser_type,
        **context_kwargs
    ):
        yield


class ErrorRecoveryMixin:
    """
    Міксин для додавання можливостей відновлення після помилок.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.error_handler = default_error_handler
        self.recovery_strategies = {}
    
    def register_recovery_strategy(self, error_type: Type[Exception], 
                                 strategy: Callable[[Exception], Any]):
        """Реєструє стратегію відновлення для типу помилки"""
        self.recovery_strategies[error_type] = strategy
    
    def try_with_recovery(self, func: Callable, *args, 
                         fallback_value: Any = None, 
                         max_retries: int = 3,
                         **kwargs) -> Any:
        """
        Виконує функцію з можливістю відновлення при помилці.
        
        Args:
            func: Функція для виконання
            fallback_value: Значення за замовчуванням при помилці
            max_retries: Максимальна кількість спроб
            *args, **kwargs: Аргументи для функції
            
        Returns:
            Результат функції або fallback_value
        """
        last_exception = None
        
        for attempt in range(max_retries + 1):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                last_exception = e
                
                # Спробуємо стратегію відновлення
                for error_type, strategy in self.recovery_strategies.items():
                    if isinstance(e, error_type):
                        try:
                            recovery_result = strategy(e)
                            if recovery_result is not None:
                                return recovery_result
                        except Exception:
                            continue
                
                # Якщо це остання спроба, припиняємо
                if attempt == max_retries:
                    break
                
                # Логуємо спробу відновлення
                self.error_handler.log_error(
                    e, 
                    {'attempt': attempt + 1, 'max_retries': max_retries},
                    level=logging.WARNING
                )
        
        # Якщо всі спроби невдалі, повертаємо fallback
        if last_exception:
            self.error_handler.log_error(last_exception)
        return fallback_value


def safe_execute(func: Callable, default_value: Any = None, 
                context: Optional[dict] = None,
                logger: Optional[logging.Logger] = None,
                max_retries: int = 1) -> Any:
    """
    Безпечно виконує функцію з обробкою помилок та можливістю повторних спроб.
    
    Args:
        func: Функція для виконання
        default_value: Значення за замовчуванням при помилці
        context: Контекст для логування
        logger: Логгер
        max_retries: Максимальна кількість спроб
        
    Returns:
        Результат функції або default_value
    """
    handler = UniversalParserErrorHandler(logger) if logger else default_error_handler
    
    for attempt in range(max_retries + 1):
        try:
            return func()
        except Exception as e:
            
            parser_error = handler.handle_exception(e, context)
            
            if attempt < max_retries:
                handler.log_error(
                    parser_error, 
                    {**(context or {}), 'attempt': attempt + 1, 'max_retries': max_retries},
                    level=logging.WARNING
                )
            else:
                handler.log_error(parser_error, context)
    
    return default_value


def validate_and_handle(validator: Callable[[Any], bool], 
                       value: Any, 
                       error_message: str,
                       error_class: Type[ParserError] = ValidationError,
                       **error_kwargs) -> Any:
    """
    Валідує значення і генерує відповідну помилку при невдачі.
    
    Args:
        validator: Функція валідації
        value: Значення для перевірки
        error_message: Повідомлення про помилку
        error_class: Клас винятку
        **error_kwargs: Додаткові аргументи для винятку
        
    Returns:
        Оригінальне значення якщо валідація пройшла
        
    Raises:
        error_class: При невдалій валідації
    """
    if not validator(value):
        raise error_class(error_message, actual_value=value, **error_kwargs)
    return value


# Спеціалізовані декоратори для різних типів парсерів

def handle_pdf_errors(reraise_as: Optional[Type[ParserError]] = PDFError,
                     logger: Optional[logging.Logger] = None):
    """Декоратор для обробки помилок PDF парсера"""
    return handle_parser_errors(
        reraise_as=reraise_as,
        parser_type='pdf',
        logger=logger
    )


def handle_html_errors(reraise_as: Optional[Type[ParserError]] = HTMLParsingError,
                      logger: Optional[logging.Logger] = None):
    """Декоратор для обробки помилок HTML парсера"""
    return handle_parser_errors(
        reraise_as=reraise_as,
        parser_type='html',
        logger=logger
    )


def handle_config_errors(reraise_as: Optional[Type[ParserError]] = ConfigError,
                        logger: Optional[logging.Logger] = None):
    """Декоратор для обробки помилок конфігурації"""
    return handle_parser_errors(
        reraise_as=reraise_as,
        parser_type='config',
        logger=logger
    )


def handle_kadastral_errors(reraise_as: Optional[Type[ParserError]] = KadastralExtractionError,
                           logger: Optional[logging.Logger] = None):
    """Декоратор для обробки помилок витягування кадастрових номерів"""
    return handle_parser_errors(
        reraise_as=reraise_as,
        parser_type='kadastral',
        logger=logger
    )


# Утиліти для специфічних операцій

class PDFErrorContext(UniversalErrorContext):
    """Спеціалізований контекст для PDF операцій"""
    
    def __init__(self, file_path: str, page_number: Optional[int] = None, **kwargs):
        super().__init__(
            file_path=file_path,
            parser_type='pdf',
            page_number=page_number,
            reraise_as=PDFError,
            **kwargs
        )


class HTMLErrorContext(UniversalErrorContext):
    """Спеціалізований контекст для HTML операцій"""
    
    def __init__(self, file_path: str, kadastral_number: Optional[str] = None, 
                 element_selector: Optional[str] = None, **kwargs):
        super().__init__(
            file_path=file_path,
            parser_type='html',
            kadastral_number=kadastral_number,
            element_selector=element_selector,
            reraise_as=HTMLParsingError,
            **kwargs
        )


class ConfigErrorContext(UniversalErrorContext):
    """Спеціалізований контекст для операцій з конфігурацією"""
    
    def __init__(self, file_path: str, config_key: Optional[str] = None, **kwargs):
        super().__init__(
            file_path=file_path,
            parser_type='config',
            config_key=config_key,
            reraise_as=ConfigError,
            **kwargs
        )


# Функції для швидкого створення контекстів

@contextmanager
def pdf_context(file_path: str, page_number: Optional[int] = None, 
               operation: str = "parsing", **kwargs):
    """Контекст для PDF операцій"""
    with PDFErrorContext(file_path=file_path, page_number=page_number, 
                        operation=operation, **kwargs):
        yield


@contextmanager
def html_context(file_path: str, kadastral_number: Optional[str] = None,
                operation: str = "parsing", **kwargs):
    """Контекст для HTML операцій"""
    with HTMLErrorContext(file_path=file_path, kadastral_number=kadastral_number,
                         operation=operation, **kwargs):
        yield


@contextmanager  
def config_context(file_path: str, config_key: Optional[str] = None,
                  operation: str = "loading", **kwargs):
    """Контекст для операцій з конфігурацією"""
    with ConfigErrorContext(file_path=file_path, config_key=config_key,
                           operation=operation, **kwargs):
        yield