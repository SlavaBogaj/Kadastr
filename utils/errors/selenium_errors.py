# --utils/errors/selenium_errors.py--
# -*- coding: utf-8 -*-
"""
Модуль для визначення помилок веб-автоматизації та Selenium операцій
"""

from .parser_errors import ParserError
from .parser_error_handler import handle_parser_errors


class SeleniumError(ParserError):
    """Базова помилка для Selenium операцій"""
    def __init__(self, message, url=None, element_selector=None, **kwargs):
        super().__init__(message, **kwargs)
        self.url = url
        self.element_selector = element_selector


class WebDriverSetupError(SeleniumError):
    """Помилка налаштування WebDriver"""
    def __init__(self, message, driver_type="Chrome", wdm_cache_dir=None, **kwargs):
        super().__init__(message, **kwargs)
        self.driver_type = driver_type
        self.wdm_cache_dir = wdm_cache_dir


class ElementNotFoundError(SeleniumError):
    """Помилка пошуку веб-елементу"""
    def __init__(self, message, element_type=None, timeout=None, **kwargs):
        super().__init__(message, **kwargs)
        self.element_type = element_type
        self.timeout = timeout


class DownloadError(SeleniumError):
    """Помилка завантаження файлу через браузер"""
    def __init__(self, message, expected_filename=None, download_timeout=None, 
                 file_type=None, **kwargs):
        super().__init__(message, **kwargs)
        self.expected_filename = expected_filename
        self.download_timeout = download_timeout
        self.file_type = file_type


class CadastralProcessingError(SeleniumError):
    """Помилка обробки кадастрового номера через веб-інтерфейс"""
    def __init__(self, message, cadastral_number=None, operation=None, **kwargs):
        super().__init__(message, **kwargs)
        self.cadastral_number = cadastral_number
        self.operation = operation


class BrowserCrashError(SeleniumError):
    """Помилка краху або недоступності браузера"""
    def __init__(self, message, requires_restart=True, **kwargs):
        super().__init__(message, **kwargs)
        self.requires_restart = requires_restart


class WebPageLoadError(SeleniumError):
    """Помилка завантаження веб-сторінки"""
    def __init__(self, message, status_code=None, response_time=None, **kwargs):
        super().__init__(message, **kwargs)
        self.status_code = status_code
        self.response_time = response_time


# Функції-помічники для створення Selenium помилок

def create_webdriver_setup_error(original_error, driver_type="Chrome", download_dir=None, wdm_cache=None):
    """Створює помилку налаштування WebDriver"""
    message = f"Помилка налаштування {driver_type} WebDriver: {original_error}"
    
    details = {
        'original_error': str(original_error),
        'driver_type': driver_type
    }
    
    if download_dir:
        details['download_dir'] = str(download_dir)
    if wdm_cache:
        details['wdm_cache_dir'] = str(wdm_cache)
    
    return WebDriverSetupError(
        message=message,
        driver_type=driver_type,
        wdm_cache_dir=wdm_cache,
        details=details
    )


def create_element_not_found_error(element_selector, timeout, page_url=None, element_type=None):
    """Створює помилку пошуку веб-елементу"""
    message = f"Елемент не знайдено: '{element_selector}' за {timeout} секунд"
    if element_type:
        message += f" (тип: {element_type})"
    
    return ElementNotFoundError(
        message=message,
        element_selector=element_selector,
        timeout=timeout,
        element_type=element_type,
        url=page_url
    )


def create_download_error(file_type, timeout, expected_filename=None, download_dir=None):
    """Створює помилку завантаження файлу"""
    if expected_filename:
        message = f"Не вдалося завантажити {file_type} файл '{expected_filename}' за {timeout} секунд"
    else:
        message = f"Не вдалося завантажити новий {file_type} файл за {timeout} секунд"
    
    return DownloadError(
        message=message,
        expected_filename=expected_filename,
        download_timeout=timeout,
        file_type=file_type,
        details={'download_dir': str(download_dir)} if download_dir else None
    )


def create_cadastral_processing_error(cadastral_number, operation, original_error):
    """Створює помилку обробки кадастрового номера"""
    message = f"Помилка обробки кадастрового номера {cadastral_number} при операції '{operation}': {original_error}"
    
    return CadastralProcessingError(
        message=message,
        cadastral_number=cadastral_number,
        operation=operation,
        details={'original_error': str(original_error)}
    )


def create_browser_crash_error(original_error, crash_type="unknown"):
    """Створює помилку краху браузера"""
    message = f"Браузер став недоступним ({crash_type}): {original_error}"
    
    return BrowserCrashError(
        message=message,
        requires_restart=True,
        details={
            'crash_type': crash_type,
            'original_error': str(original_error)
        }
    )


# Декоратори для Selenium операцій

def handle_selenium_errors(reraise_as=SeleniumError, logger=None, context=None):
    """Декоратор для обробки помилок Selenium операцій"""
    return handle_parser_errors(
        reraise_as=reraise_as,
        context=context or {},
        logger=logger,
        parser_type='selenium'
    )


def handle_webdriver_errors(logger=None):
    """Декоратор для обробки помилок WebDriver"""
    return handle_selenium_errors(
        reraise_as=WebDriverSetupError,
        logger=logger,
        context={'component': 'webdriver'}
    )


def handle_download_errors(file_type=None, logger=None):
    """Декоратор для обробки помилок завантаження"""
    return handle_selenium_errors(
        reraise_as=DownloadError,
        logger=logger,
        context={'component': 'download', 'file_type': file_type}
    )


def handle_element_errors(element_type=None, logger=None):
    """Декоратор для обробки помилок пошуку елементів"""
    return handle_selenium_errors(
        reraise_as=ElementNotFoundError,
        logger=logger,
        context={'component': 'element_search', 'element_type': element_type}
    )


def handle_cadastral_errors(logger=None):
    """Декоратор для обробки помилок кадастрових операцій"""
    return handle_selenium_errors(
        reraise_as=CadastralProcessingError,
        logger=logger,
        context={'component': 'cadastral_processing'}
    )