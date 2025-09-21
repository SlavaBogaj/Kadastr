# main_orchestrator.py
# -*- coding: utf-8 -*-

import logging
import time
from pathlib import Path
from selenium.common.exceptions import WebDriverException, TimeoutException, NoSuchElementException
from app import run_parser_list_kadastr

# Імпортуємо всі необхідні функції та константи з наших модулів
from constants import (
    DATA_FILE_KADASTR_LIST, 
    DATA_DIR_RAW,
    PAUSE_BETWEEN_REQUESTS_SECONDS, 
    DOWNLOAD_PDF_ENABLED,
    FLAG_PDF_OR_TEXT_LIST
)
from utils.utils import load_cadastral_numbers, normalize_cadastral_number_for_filename
from utils.loggers.logger_config import setup_logging
from selenium_core import setup_driver, process_cadastral_number_web

def main():
    """
    Основна функція-оркестратор для запуску процесу збору, парсингу та конвертації даних.
    """
    
    # 1. Налаштування логування
    try:
        setup_logging()
        logging.info("Запуск програми парсингу кадастрових даних")
        logging.info("=" * 60)
    except Exception as e:
        print(f"Критична помилка налаштування логування: {e}")
        return
    
    # 2. Створення необхідних директорій
    try:
        DATA_DIR_RAW.mkdir(parents=True, exist_ok=True)
        logging.info(f"Директорія для сирих даних готова: {DATA_DIR_RAW}")
    except Exception as e:
        logging.critical(f"Неможливо створити директорію для даних: {e}")
        return
    
    # 3. Завантаження та очищення кадастрових номерів
    if FLAG_PDF_OR_TEXT_LIST:
        try:
            run_parser_list_kadastr()
            cadastral_numbers = load_cadastral_numbers(DATA_FILE_KADASTR_LIST)
            if not cadastral_numbers:
                logging.error("Немає кадастрових номерів для обробки. Завершення роботи.")
                return
        except FileNotFoundError:
            logging.critical(f"Файл '{DATA_FILE_KADASTR_LIST.name}' не знайдено. Будь ласка, створіть його.")
            return
        except Exception as e:
            logging.critical(f"Критична помилка під час завантаження кадастрових номерів: {e}")
            return

    # 4. Налаштування Selenium WebDriver
    driver = None
    try:
        # Використовуємо базову директорію DATA_DIR_RAW, а конкретні папки 
        # для кадастрових номерів будуть створюватися динамічно
        driver = setup_driver(DATA_DIR_RAW)
    except Exception as e:
        logging.critical(f"Не вдалося налаштувати Selenium WebDriver. Програма не може продовжити: {e}")
        return

    # 5. Основний цикл обробки кадастрових номерів
    processed_count = 0
    failed_cadastrals = []
    initial_prompt_given = False # Прапорець для одноразового запиту на вхід

    # Замінюємо цикл for на while
    i = 0
    while i < len(cadastral_numbers):
        cad_num = cadastral_numbers[i]
        logging.info(f"\n--- Обробка {i+1}/{len(cadastral_numbers)}: Кадастровий номер {cad_num} ---")
        normalized_cad_num_for_filename = normalize_cadastral_number_for_filename(cad_num)

        try:
            # 5.1. Веб-взаємодія (завантаження JSON та PDF)
            # Якщо повертається True, це означає, що була показана підказка про ручний вхід
            if process_cadastral_number_web(driver, cad_num, initial_prompt_given):
                initial_prompt_given = True
                # Якщо був запит на вхід, ми повертаємося до початку циклу,
                # не збільшуючи 'i', щоб обробка того ж номера повторилася.
                continue

            # Якщо попередній виклик не був для підказки, то він завершив обробку
            initial_prompt_given = True

            # 5.2. Парсинг PDF (якщо PDF був завантажений)
            # Тепер PDF файл буде в папці конкретного кадастрового номера
            cadastral_folder = DATA_DIR_RAW / normalized_cad_num_for_filename
            pdf_path_to_parse = cadastral_folder / f"{normalized_cad_num_for_filename}.pdf"
            
            if DOWNLOAD_PDF_ENABLED and pdf_path_to_parse.exists():
                logging.info(f"Виклик парсера PDF для {pdf_path_to_parse.name}...")
                # Тут можна додати виклик парсера PDF, якщо він є
                # parse_pdf_file(pdf_path_to_parse)
                
            elif DOWNLOAD_PDF_ENABLED:
                logging.warning(f"PDF файл не знайдено для парсингу: {pdf_path_to_parse}. Пропуск парсингу.")
            else:
                logging.info("Парсинг PDF пропущено, оскільки завантаження PDF вимкнено.")

            # 5.3. Перевірка наявності JSON файлу
            json_path = cadastral_folder / f"{normalized_cad_num_for_filename}.json"
            if json_path.exists():
                logging.info(f"JSON файл знайдено: {json_path.name}")
            else:
                # Перевіряємо наявність оригінального файлу coordinates.json
                coords_path = cadastral_folder / "coordinates.json"
                if coords_path.exists():
                    logging.info(f"Знайдено оригінальний файл coordinates.json")
                else:
                    logging.warning(f"Жодного JSON файлу не знайдено в папці: {cadastral_folder}")

            processed_count += 1
            logging.info(f"Успішно оброблено кадастровий номер: {cad_num}")

            i += 1 # Обробка успішна, переходимо до наступного номера

        except (WebDriverException, TimeoutException, NoSuchElementException, FileNotFoundError) as e:
            logging.error(f"Помилка обробки кадастрового номера '{cad_num}': {e}. Додано до списку невдалих.", exc_info=True)
            failed_cadastrals.append(cad_num)
            i += 1 # Помилка, переходимо до наступного номера
            
        except Exception as e:
            logging.error(f"Неочікувана помилка під час обробки кадастрового номера '{cad_num}': {e}. Додано до списку невдалих.", exc_info=True)
            failed_cadastrals.append(cad_num)
            i += 1 # Помилка, переходимо до наступного номера
        
        # Пауза між запитами, щоб не перевантажувати сервер
        if i < len(cadastral_numbers):
            logging.info(f"Пауза на {PAUSE_BETWEEN_REQUESTS_SECONDS} секунд перед наступним запитом...")
            time.sleep(PAUSE_BETWEEN_REQUESTS_SECONDS)

    # 6. Звіт про результати
    logging.info(f"\n{'='*60}")
    logging.info(f"ПІДСУМКИ ОБРОБКИ:")
    logging.info(f"Загальна кількість кадастрових номерів: {len(cadastral_numbers)}")
    logging.info(f"Успішно оброблено: {processed_count}")
    logging.info(f"Невдалих обробок: {len(failed_cadastrals)}")
    
    if failed_cadastrals:
        logging.warning(f"Список невдалих кадастрових номерів:")
        for failed_cad in failed_cadastrals:
            logging.warning(f"  - {failed_cad}")
            
        # Зберігаємо список невдалих у файл для повторної обробки
        failed_file = DATA_DIR_RAW / "failed_cadastrals.txt"
        try:
            with open(failed_file, 'w', encoding='utf-8') as f:
                for failed_cad in failed_cadastrals:
                    f.write(f"{failed_cad}\n")
            logging.info(f"Список невдалих кадастрових номерів збережено у: {failed_file}")
        except Exception as e:
            logging.error(f"Не вдалося зберегти список невдалих номерів: {e}")
    else:
        logging.info("Всі кадастрові номери оброблено успішно!")
    
    # 7. Закриття WebDriver
    if driver:
        logging.info("Закриття Chrome WebDriver...")
        try:
            driver.quit()
            logging.info("WebDriver успішно закрито.")
        except Exception as e:
            logging.warning(f"Помилка при закритті WebDriver: {e}")
    
    logging.info("--- Програма завершила роботу ---")
    logging.info(f"{'='*60}")

if __name__ == "__main__":
    main()