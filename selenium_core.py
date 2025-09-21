# selenium_core.py
# -*- coding: utf-8 -*-

import logging
import time
import platform
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    WebDriverException,
)

# Імпортуємо константи та шляхи з нашого модуля конфігурації
from constants import (
    URL_TEMPLATE,
    DOWNLOAD_TIMEOUT_SECONDS,
    WEB_ELEMENT_TIMEOUT_SECONDS,
    DATA_DIR_RAW,
    DOWNLOAD_PDF_ENABLED,
    PDF_BUTTON_TEXT,
    USER_HOME_DIR
)

# Імпортуємо допоміжні функції для нормалізації кадастрових номерів
from utils.utils import normalize_cadastral_number_for_filename

# Ініціалізуємо логер
logger = logging.getLogger(__name__)


def setup_driver(download_default_directory: Path):
    """
    Налаштовує та повертає екземпляр Chrome WebDriver.
    Встановлює параметри завантаження та інші опції браузера.
    """
    # Переконуємося, що директорія існує
    download_default_directory.mkdir(parents=True, exist_ok=True)
    
    logger.info(
        f"Налаштування Chrome WebDriver для завантажень у: {download_default_directory}"
    )
    chrome_options = Options()

    # Налаштування для завантажень
    prefs = {
        "download.default_directory": str(download_default_directory.resolve()),
        "download.prompt_for_download": False,  # Не показувати вікно "Зберегти як"
        "download.directory_upgrade": True,  # Дозволити Chrome керувати шляхами завантажень
        "plugins.always_open_pdf_externally": True,  # Автоматично відкривати PDF, не вбудовувати у браузер
        "safeBrowse.enabled": True,  # Увімкнути Safe Browse (рекомендовано)
        "profile.default_content_settings.popups": 0,  # Блокувати спливаючі вікна
        "profile.default_content_setting_values.automatic_downloads": 1,  # Дозволити автоматичні завантаження
    }
    chrome_options.add_experimental_option("prefs", prefs)

    # Запобігання виявленню автоматизації
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")

    # --- Опції для безголового режиму (робота без графічного інтерфейсу) ---
    # Якщо ви хочете запускати браузер у фоновому режимі без відкриття вікна, розкоментуйте ці рядки.
    # chrome_options.add_argument('--headless')
    # chrome_options.add_argument('--window-size=1920x1080')
    # chrome_options.add_argument('--disable-gpu') # Зазвичай потрібна для headless на Linux

    # --- Специфічні опції для Linux (якщо виникають проблеми на Linux) ---
    if platform.system() == "Linux":
        # chrome_options.add_argument("--no-sandbox")
        # chrome_options.add_argument("--disable-dev-shm-usage")
        # chrome_options.add_argument("--disable-gpu")
        pass  # Залишаємо поки що без специфічних аргументів за замовчуванням

    try:
        # Автоматично завантажує та встановлює відповідний chromedriver
        service = ChromeService(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=chrome_options)
        logger.info("Chrome WebDriver успішно налаштовано та запущено.")
        return driver
    except WebDriverException as e:
        logger.error(f"Помилка під час налаштування WebDriver: {e}")
        logger.error(
            "Переконайтеся, що Google Chrome встановлено. WebDriverManager спробує завантажити відповідний chromedriver."
        )
        logger.error(
            f"Якщо помилка повторюється, спробуйте видалити теку '.wdm' у вашій домашній директорії користувача ({USER_HOME_DIR / '.wdm'}), щоб WebDriverManager завантажив драйвер знову."
        )
        raise  # Прокидаємо виняток, щоб основний скрипт міг зупинити роботу


def _handle_page_errors(driver: webdriver.Chrome, max_retries: int = 3) -> bool:
    """
    Перевіряє наявність помилок на сторінці та намагається їх обробити.
    
    Args:
        driver: Екземпляр WebDriver
        max_retries: Максимальна кількість спроб оновлення сторінки
        
    Returns:
        bool: True якщо знайдено повідомлення про відсутність інформації, False - інакше
    """
    retry_count = 0
    
    while retry_count < max_retries:
        try:
            # Перевіряємо різні варіанти повідомлень про помилки та відсутність даних
            error_selectors = [
                # Спливаючі вікна з помилками
                "//div[contains(text(), 'помилка транзакції')]",
                "//div[contains(text(), 'оновіть сторінку')]", 
                "//div[contains(text(), 'Помилка транзакції')]",
                "//div[contains(text(), 'Оновіть сторінку')]",
                # Повідомлення про відсутність інформації
                "//div[contains(text(), 'інформація відсутня')]",
                "//div[contains(text(), 'Інформація відсутня')]",
                "//div[contains(text(), 'немає даних')]",
                "//div[contains(text(), 'Немає даних')]",
                "//div[contains(text(), 'дані не знайдено')]",
                "//div[contains(text(), 'Дані не знайдено')]",
                # Модальні вікна
                "//div[@class='modal' and contains(.//text(), 'помилка')]",
                "//div[@role='dialog' and contains(.//text(), 'помилка')]",
                "//div[@class='modal' and contains(.//text(), 'відсутня')]",
                "//div[@role='dialog' and contains(.//text(), 'відсутня')]",
                # Алерти та нотифікації
                "//div[contains(@class, 'alert') and contains(.//text(), 'помилка')]",
                "//div[contains(@class, 'error') and contains(.//text(), 'транзакці')]",
                "//div[contains(@class, 'alert') and contains(.//text(), 'відсутня')]",
                # Кнопки закриття помилок
                "//button[contains(text(), 'OK') or contains(text(), 'Закрити')]",
                "//button[@class='close' or @aria-label='Close']",
            ]
            
            error_found = False
            info_missing = False
            
            for selector in error_selectors:
                try:
                    error_elements = driver.find_elements(By.XPATH, selector)
                    if error_elements:
                        element_text = error_elements[0].text.lower() if error_elements[0].text else ""
                        
                        # Перевіряємо, чи це повідомлення про відсутність інформації
                        if any(keyword in element_text for keyword in ['відсутня', 'немає даних', 'не знайдено']):
                            logger.warning(f"Знайдено повідомлення про відсутність інформації: {selector}")
                            info_missing = True
                        else:
                            logger.warning(f"Знайдено помилку на сторінці: {selector}")
                        
                        error_found = True
                        
                        # Намагаємося закрити спливаюче вікно
                        for element in error_elements:
                            if element.is_displayed():
                                try:
                                    if element.tag_name == "button":
                                        element.click()
                                        logger.info("Закрито спливаюче вікно з помилкою")
                                        time.sleep(1)
                                    break
                                except Exception as e:
                                    logger.debug(f"Не вдалося натиснути елемент: {e}")
                        break
                        
                except Exception as e:
                    logger.debug(f"Помилка при перевірці селектора {selector}: {e}")
                    continue
            
            # Якщо знайдено повідомлення про відсутність інформації, повертаємо True
            if info_missing:
                return True
            
            if error_found and not info_missing:
                retry_count += 1
                if retry_count < max_retries:
                    logger.info(f"Оновлення сторінки через помилку (спроба {retry_count}/{max_retries})")
                    driver.refresh()
                    time.sleep(3)  # Чекаємо завантаження сторінки
                    continue
                else:
                    logger.error(f"Досягнуто максимальної кількості спроб ({max_retries}) оновлення сторінки")
                    raise WebDriverException("Неможливо обробити помилки на сторінці після кількох спроб")
            else:
                # Якщо помилок не знайдено, виходимо з циклу
                break
                
        except Exception as e:
            logger.warning(f"Помилка під час обробки помилок сторінки: {e}")
            break
    
    return False


def _wait_for_file_download_status(
    download_dir: Path,
    expected_filename: str,
    timeout: int,
    is_pdf: bool = False,
    initial_files: set = None,
) -> Path:
    """
    Внутрішня допоміжна функція для очікування завершення завантаження файлу.
    Підтримує очікування як конкретного файлу (для JSON), так і будь-якого нового PDF.
    """
    crdownload_extension = ".crdownload"

    start_time = time.time()
    if is_pdf:
        logger.info(
            f"Очікування нового файлу з розширенням '.pdf' в теці '{download_dir}' (тайм-аут: {timeout}с)"
        )
        if initial_files is None:  # Забезпечуємо наявність початкового списку
            initial_files = {f for f in download_dir.iterdir() if f.is_file()}
    else:
        full_path_to_file = download_dir / expected_filename
        full_path_to_crdownload = download_dir / (
            expected_filename + crdownload_extension
        )
        logger.info(
            f"Очікування завантаження файлу: '{expected_filename}' в теку '{download_dir}' (тайм-аут: {timeout}с)"
        )

    while time.time() - start_time < timeout:
        if is_pdf:
            current_files = {f for f in download_dir.iterdir() if f.is_file()}
            new_files = current_files - initial_files

            for new_file in new_files:
                if new_file.suffix == ".pdf":
                    # Перевіряємо, чи немає тимчасового файлу завантаження
                    if not (
                        download_dir / (new_file.name + crdownload_extension)
                    ).exists():
                        try:
                            file_size = new_file.stat().st_size
                            if file_size > 0:
                                logger.info(
                                    f"Знайдено та завантажено новий PDF файл '{new_file.name}' (розмір: {file_size} байт)."
                                )
                                return new_file
                            else:
                                logger.debug(
                                    f"Файл '{new_file.name}' має нульовий розмір, очікування..."
                                )
                        except OSError as e:
                            logger.warning(
                                f"Не вдалося отримати розмір файлу '{new_file.name}': {e}"
                            )
                    else:
                        logger.debug(
                            f"Файл '{new_file.name}' все ще завантажується (знайдено .crdownload)."
                        )
            logger.debug("Все ще очікуємо на PDF файл...")
        else:  # Очікування конкретного JSON файлу
            file_exists = full_path_to_file.exists()
            crdownload_exists = full_path_to_crdownload.exists()

            if file_exists and not crdownload_exists:
                try:
                    file_size = full_path_to_file.stat().st_size
                    if file_size > 0:
                        logger.info(
                            f"Файл '{expected_filename}' успішно завантажено (розмір: {file_size} байт)."
                        )
                        return full_path_to_file
                    else:
                        logger.warning(
                            f"Файл '{expected_filename}' завантажено, але має нульовий розмір. Спроба продовжити очікування..."
                        )
                except OSError as e:
                    logger.warning(
                        f"Не вдалося отримати розмір файлу '{expected_filename}': {e}"
                    )

            if crdownload_exists:
                logger.debug(
                    f"Файл '{expected_filename}' все ще завантажується (знайдено .crdownload)..."
                )
            elif not file_exists:
                logger.debug(f"Файл '{expected_filename}' ще не з'явився...")

        time.sleep(0.5)  # Пауза перед наступною перевіркою

    # Якщо тайм-аут вичерпано
    if is_pdf:
        raise FileNotFoundError(
            f"Тайм-аут: Новий PDF файл не знайдено в теці '{download_dir}' після {timeout} секунд."
        )
    else:
        if full_path_to_crdownload.exists():
            raise FileNotFoundError(
                f"Тайм-аут: Файл '{expected_filename}' все ще завантажується (існує .crdownload) або завантаження не вдалося після {timeout} секунд."
            )
        elif not full_path_to_file.exists():
            raise FileNotFoundError(
                f"Тайм-аут: Файл '{expected_filename}' не знайдено в теці '{download_dir}' після {timeout} секунд."
            )
        else:
            raise FileNotFoundError(
                f"Тайм-аут: Завантаження файлу '{expected_filename}' не вдалося підтвердити належним чином протягом {timeout} секунд (файл існує, але міг бути не повністю записаний або мати нульовий розмір)."
            )


def update_download_directory(driver: webdriver.Chrome, new_download_path: Path):
    """
    Динамічно змінює директорію завантажень для поточної сесії браузера.
    
    Args:
        driver: Екземпляр WebDriver
        new_download_path: Новий шлях для завантажень
    """
    # Переконуємося, що директорія існує
    new_download_path.mkdir(parents=True, exist_ok=True)
    
    logger.info(f"Зміна директорії завантажень на: {new_download_path}")
    
    # Виконуємо JavaScript для зміни налаштувань завантаження
    driver.execute_cdp_cmd('Page.setDownloadBehavior', {
        'behavior': 'allow',
        'downloadPath': str(new_download_path.resolve())
    })


def process_cadastral_number_web(
    driver: webdriver.Chrome, cadastral_number: str, initial_prompt_given: bool = False
) -> bool:
    """
    Виконує повний цикл веб-взаємодії для одного кадастрового номера:
    перехід на сторінку, завантаження JSON та PDF (якщо увімкнено), перейменування файлів.
    
    Returns:
        bool: True якщо була показана підказка про ручний вхід, False - якщо обробка завершена
    """
    logger.info(f"Обробка кадастрового номера: {cadastral_number}")

    # Створюємо окрему папку для кожного кадастрового номера
    normalized_cad_num = normalize_cadastral_number_for_filename(cadastral_number)
    cadastral_download_directory = DATA_DIR_RAW / normalized_cad_num
    cadastral_download_directory.mkdir(parents=True, exist_ok=True)
    
    # Змінюємо директорію завантажень на папку кадастрового номера
    update_download_directory(driver, cadastral_download_directory)
    
    # Зберігаємо список файлів у директорії завантажень до початку операції,
    # щоб відстежити нові файли після завантажень.
    initial_files_in_download_dir = {
        f for f in cadastral_download_directory.iterdir() if f.is_file()
    }

    try:
        url = URL_TEMPLATE + cadastral_number
        driver.get(url)
        logger.info(f"Перехід на URL: {url}")

        if not initial_prompt_given:
            manual_input_prompt = (
                "\nЯкщо для доступу до сайту потрібен вхід (логін/пароль/тощо), "
                "будь ласка, виконайте його зараз у вікні браузера.\n"
                "Після успішного входу, поверніться сюди та натисніть Enter, щоб продовжити..."
            )
            try:
                input(manual_input_prompt)
                logger.info("Продовження роботи після можливого ручного входу.")
            except KeyboardInterrupt:
                logger.warning(
                    "Ручне введення перервано користувачем. Спроба продовжити..."
                )
            except Exception as e_input:
                logger.warning(
                    f"Помилка під час очікування ручного введення: {e_input}"
                )
            # Повертаємо True, щоб сигналізувати, що підказка була показана
            # і не показувати її для наступних кадастрових номерів.
            return True

        # Перевіряємо наявність помилок на сторінці та спробуємо їх обробити
        info_missing = _handle_page_errors(driver)
        
        # Якщо інформація відсутня в базі, створюємо порожню папку і завершуємо обробку
        if info_missing:
            logger.warning(f"Інформація для кадастрового номера {cadastral_number} відсутня в базі. Створено порожню папку.")
            return False  # Обробка завершена успішно, хоча файли не завантажені

        # --- JSON Download Logic ---
        # Пробуємо знайти кнопку "Переглянути" з повторними спробами
        max_view_attempts = 3
        view_button = None
        
        for view_attempt in range(max_view_attempts):
            try:
                view_button_xpath = '//button[text()="Переглянути"]'
                view_button = WebDriverWait(driver, WEB_ELEMENT_TIMEOUT_SECONDS).until(
                    EC.element_to_be_clickable((By.XPATH, view_button_xpath))
                )
                break
            except TimeoutException:
                logger.warning(f"Спроба {view_attempt + 1}: Кнопку 'Переглянути' не знайдено")
                if view_attempt < max_view_attempts - 1:
                    logger.info("Перевіряємо помилки на сторінці...")
                    info_missing = _handle_page_errors(driver)
                    if info_missing:
                        logger.warning(f"Інформація для кадастрового номера {cadastral_number} відсутня в базі після повторної перевірки.")
                        return False  # Обробка завершена
                    time.sleep(2)
                else:
                    logger.error("Кнопку 'Переглянути' не знайдено після всіх спроб")
                    raise TimeoutException("Не вдалося знайти кнопку 'Переглянути' на сторінці")
        
        view_button.click()
        logger.info("Натиснуто кнопку 'Переглянути'.")

        # Знову перевіряємо помилки після натискання кнопки
        info_missing = _handle_page_errors(driver)
        if info_missing:
            logger.warning(f"Інформація для кадастрового номера {cadastral_number} відсутня в базі після натискання 'Переглянути'.")
            return False  # Обробка завершена

        # Пробуємо знайти посилання для завантаження координат
        download_json_link_text = "Завантажити координати"
        try:
            download_json_link = WebDriverWait(driver, WEB_ELEMENT_TIMEOUT_SECONDS).until(
                EC.element_to_be_clickable((By.LINK_TEXT, download_json_link_text))
            )
        except TimeoutException:
            logger.error(f"Посилання '{download_json_link_text}' не знайдено")
            # Перевіряємо помилки ще раз перед викиданням помилки
            info_missing = _handle_page_errors(driver)
            if info_missing:
                logger.warning(f"Інформація для кадастрового номера {cadastral_number} відсутня в базі (посилання не знайдено).")
                return False  # Обробка завершена
            raise TimeoutException(f"Не вдалося знайти посилання '{download_json_link_text}'")


        # Видаляємо старий файл 'coordinates.json', якщо він існує, перед завантаженням нового
        expected_json_server_filename = "coordinates.json"
        path_to_potentially_old_json_file = (
            cadastral_download_directory / expected_json_server_filename
        )
        if path_to_potentially_old_json_file.exists():
            try:
                path_to_potentially_old_json_file.unlink()
                logger.info(
                    f"Видалено попередній JSON файл: {path_to_potentially_old_json_file}"
                )
            except OSError as e_remove_old:
                logger.warning(
                    f"Не вдалося видалити попередній '{path_to_potentially_old_json_file}': {e_remove_old}"
                )

        # Пробуємо завантажити JSON файл з повторними спробами
        download_attempts = 3
        downloaded_json_file_path = None
        
        for attempt in range(download_attempts):
            try:
                logger.info(f"Спроба завантаження JSON (спроба {attempt + 1}/{download_attempts})")
                download_json_link.click()
                logger.info(
                    f"Натиснуто посилання 'Завантажити координати'. Очікується файл '{expected_json_server_filename}'."
                )

                # Очікуємо завершення завантаження JSON
                downloaded_json_file_path = _wait_for_file_download_status(
                    cadastral_download_directory,
                    expected_json_server_filename,
                    DOWNLOAD_TIMEOUT_SECONDS,
                )
                break  # Якщо завантаження успішне, виходимо з циклу
                
            except FileNotFoundError as e_download:
                logger.warning(f"Спроба {attempt + 1} завантаження не вдалася: {e_download}")
                
                if attempt < download_attempts - 1:  # Якщо це не остання спроба
                    logger.info("Перевіряємо помилки на сторінці перед повторною спробою...")
                    _handle_page_errors(driver)
                    
                    # Оновлюємо директорію завантажень після можливого оновлення сторінки
                    update_download_directory(driver, cadastral_download_directory)
                    
                    # Знову знаходимо посилання для завантаження (воно могло змінитися після оновлення)
                    try:
                        download_json_link = WebDriverWait(driver, WEB_ELEMENT_TIMEOUT_SECONDS).until(
                            EC.element_to_be_clickable((By.LINK_TEXT, download_json_link_text))
                        )
                    except TimeoutException:
                        logger.error("Не вдалося знайти посилання 'Завантажити координати' після обробки помилок")
                        raise
                    
                    time.sleep(2)  # Пауза перед повторною спробою
                else:
                    logger.error(f"Всі {download_attempts} спроби завантаження JSON не вдалися")
                    raise  # Прокидаємо останню помилку
        
        if not downloaded_json_file_path:
            raise FileNotFoundError("Не вдалося завантажити JSON файл після всіх спроб")

        # Перейменовуємо JSON файл на кадастровий номер (тільки якщо назва відрізняється)
        if downloaded_json_file_path.name != f"{normalized_cad_num}.json":
            new_json_file_name = f"{normalized_cad_num}.json"
            new_full_json_path = cadastral_download_directory / new_json_file_name

            if new_full_json_path.exists():
                logger.warning(
                    f"JSON файл '{new_full_json_path.name}' вже існує. Буде перезаписано."
                )
                try:
                    new_full_json_path.unlink()
                except OSError as e_remove_target:
                    logger.error(
                        f"Не вдалося видалити існуючий '{new_full_json_path.name}' для перезапису: {e_remove_target}"
                    )
                    # Якщо не можемо видалити, додаємо суфікс часу, щоб уникнути конфлікту
                    timestamp_suffix = time.strftime("%Y%m%d%H%M%S")
                    new_json_file_name = f"{normalized_cad_num}_{timestamp_suffix}.json"
                    new_full_json_path = cadastral_download_directory / new_json_file_name
                    logger.info(
                        f"Збереження JSON під новим ім'ям зі суфіксом: {new_json_file_name}"
                    )

            downloaded_json_file_path.rename(new_full_json_path)
            logger.info(
                f"JSON файл перейменовано на: '{new_json_file_name}' у '{cadastral_download_directory}'"
            )
        else:
            logger.info(
                f"JSON файл вже має правильну назву: '{downloaded_json_file_path.name}' у '{cadastral_download_directory}'"
            )

        # --- PDF Download Logic ---
        if DOWNLOAD_PDF_ENABLED:
            try:
                download_pdf_link = WebDriverWait(
                    driver, WEB_ELEMENT_TIMEOUT_SECONDS
                ).until(EC.element_to_be_clickable((By.LINK_TEXT, PDF_BUTTON_TEXT)))

                download_pdf_link.click()
                logger.info(
                    f"Натиснуто посилання '{PDF_BUTTON_TEXT}'. Очікується PDF файл."
                )

                # Очікуємо появи будь-якого нового PDF файлу
                downloaded_pdf_file_path = _wait_for_file_download_status(
                    cadastral_download_directory,
                    expected_filename="",  # Не використовується для is_pdf=True
                    timeout=DOWNLOAD_TIMEOUT_SECONDS,
                    is_pdf=True,
                    initial_files=initial_files_in_download_dir,
                )

                # Перейменовуємо PDF файл на кадастровий номер (тільки якщо назва відрізняється)
                if downloaded_pdf_file_path.name != f"{normalized_cad_num}.pdf":
                    new_pdf_file_name = f"{normalized_cad_num}.pdf"
                    new_full_pdf_path = cadastral_download_directory / new_pdf_file_name

                    if new_full_pdf_path.exists():
                        logger.warning(
                            f"PDF файл '{new_full_pdf_path.name}' вже існує. Буде перезаписано."
                        )
                        try:
                            new_full_pdf_path.unlink()
                        except OSError as e_remove_target_pdf:
                            logger.error(
                                f"Не вдалося видалити існуючий '{new_full_pdf_path.name}' для перезапису: {e_remove_target_pdf}"
                            )
                            # Якщо не можемо видалити, додаємо суфікс часу
                            timestamp_suffix = time.strftime("%Y%m%d%H%M%S")
                            new_pdf_file_name = (
                                f"{normalized_cad_num}_{timestamp_suffix}.pdf"
                            )
                            new_full_pdf_path = cadastral_download_directory / new_pdf_file_name
                            logger.info(
                                f"Збереження PDF під новим ім'ям зі суфіксом: {new_pdf_file_name}"
                            )

                    downloaded_pdf_file_path.rename(new_full_pdf_path)
                    logger.info(
                        f"PDF файл перейменовано на: '{new_pdf_file_name}' у '{cadastral_download_directory}'"
                    )
                else:
                    logger.info(
                        f"PDF файл вже має правильну назву: '{downloaded_pdf_file_path.name}' у '{cadastral_download_directory}'"
                    )

            except TimeoutException:
                logger.error(
                    f"Тайм-аут: Не знайдено кнопку '{PDF_BUTTON_TEXT}' або PDF файл не завантажився для {cadastral_number}."
                )
            except NoSuchElementException:
                logger.error(
                    f"Елемент кнопки '{PDF_BUTTON_TEXT}' не знайдено для {cadastral_number}. Можливо, вона відсутня або текст кнопки інший."
                )
            except FileNotFoundError as e_pdf_fnf:
                logger.error(
                    f"Помилка завантаження/знаходження PDF файлу для {cadastral_number}: {e_pdf_fnf}"
                )
            except Exception as e_pdf:
                logger.error(
                    f"Неочікувана помилка під час завантаження PDF для {cadastral_number}: {e_pdf}",
                    exc_info=True,
                )
        else:
            logger.info("Завантаження PDF пропущено (вимкнено в конфігурації).")

    except TimeoutException:
        logger.error(
            f"Тайм-аут під час веб-взаємодії для {cadastral_number}. Елемент не з'явився вчасно."
        )
        raise  # Прокидаємо, щоб головний скрипт міг відслідковувати помилки
    except NoSuchElementException:
        logger.error(
            f"Елемент не знайдено на сторінці для {cadastral_number}. Перевірте XPATH/LINK_TEXT."
        )
        raise
    except FileNotFoundError as e_fnf:
        logger.error(
            f"Помилка завантаження/знаходження файлу для {cadastral_number}: {e_fnf}"
        )
        raise
    except WebDriverException as e_wd:
        logger.error(
            f"Критична помилка WebDriver під час обробки {cadastral_number}: {e_wd}"
        )
        # Ці помилки вказують на проблему з браузером, яка вимагає перезапуску
        if (
            "browser no longer reachable" in str(e_wd).lower()
            or "session deleted because of page crash" in str(e_wd).lower()
            or "unable to connect to renderer" in str(e_wd).lower()
        ):
            logger.critical(
                "Браузер став недосяжним або впав. Роботу скрипта може бути припинено."
            )
        raise  # Прокидаємо далі

    except Exception as e_loop:
        logger.error(
            f"Неочікувана помилка під час веб-взаємодії для {cadastral_number}: {e_loop}",
            exc_info=True,
        )
        raise  # Прокидаємо, щоб головний скрипт міг відслідковувати помилки

    return False  # Повертаємо False, оскільки підказка не була показана в цьому виклику