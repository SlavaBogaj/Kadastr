# utils/parsers/parser_list_kadastr_numbers.py
# -*- coding: utf-8 -*-

import fitz
import re
import logging
from typing import List
from pathlib import Path

# Імпортуємо систему обробки помилок
from utils.errors import (
    PDFError,
    DataExtractionError,
    KadastralExtractionError,
    FileProcessingError,
    handle_pdf_errors,
    pdf_context,
    safe_execute,
    validate_and_handle,
    create_kadastral_format_error,
    create_pdf_page_error
)

logger = logging.getLogger(__name__)


@handle_pdf_errors()
def extract_cadastr_numbers(file_path: str) -> List[str]:
    """
    Витягує кадастрові номери з PDF-файлу з покращеною обробкою помилок.

    Args:
        file_path (str): Шлях до PDF-файлу.

    Returns:
        List[str]: Відсортований список унікальних кадастрових номерів.
        
    Raises:
        PDFError: При помилках роботи з PDF
        KadastralExtractionError: При помилках витягування кадастрових номерів
    """
    file_path = Path(file_path)
    all_tables_data = []
    
    with pdf_context(str(file_path), operation="extraction"):
        # Перевіряємо існування файлу
        if not file_path.exists():
            raise FileProcessingError(
                f"PDF файл не знайдено: {file_path}",
                file_path=str(file_path),
                operation="read",
                file_type="PDF"
            )
        
        logger.info(f"Відкриваю PDF файл: {file_path}")
        
        # Відкриваємо та обробляємо PDF
        try:
            with fitz.open(str(file_path)) as doc:
                logger.info(f"PDF містить {len(doc)} сторінок")
                
                for page_number in range(len(doc)):
                    page_data = _extract_tables_from_page(
                        doc[page_number], 
                        page_number + 1, 
                        str(file_path)
                    )
                    all_tables_data.extend(page_data)
                    
        except fitz.fitz.FileDataError as e:
            raise PDFError(
                f"Пошкоджений або невірний PDF файл: {e}",
                file_path=str(file_path)
            )
        except Exception as e:
            raise PDFError(
                f"Невідома помилка при роботі з PDF: {e}",
                file_path=str(file_path)
            )
    
    # Витягуємо кадастрові номери
    cadastral_numbers = _process_extracted_data(all_tables_data, str(file_path))
    
    logger.info(f"✅ Успішно витягнуто {len(cadastral_numbers)} кадастрових номерів")
    return cadastral_numbers


def _extract_tables_from_page(page, page_number: int, file_path: str) -> List[List]:
    """
    Витягує таблиці з однієї сторінки PDF.
    
    Args:
        page: Об'єкт сторінки PyMuPDF
        page_number: Номер сторінки
        file_path: Шлях до файлу
        
    Returns:
        Дані з таблиць сторінки
    """
    page_data = []
    
    try:
        tabs = page.find_tables()
        if tabs.tables:
            logger.debug(f"Знайдено {len(tabs.tables)} таблиць на сторінці {page_number}")
            
            for table_idx, table in enumerate(tabs.tables):
                try:
                    extracted_data = table.extract()
                    if extracted_data:
                        page_data.extend(extracted_data)
                        logger.debug(
                            f"Таблиця {table_idx + 1}: витягнуто {len(extracted_data)} рядків"
                        )
                except Exception as e:
                    logger.warning(
                        f"Помилка витягування таблиці {table_idx + 1} "
                        f"на сторінці {page_number}: {e}"
                    )
                    continue
        else:
            logger.debug(f"Таблиці не знайдено на сторінці {page_number}")
            
    except Exception as e:
        raise create_pdf_page_error(file_path, page_number, str(e))
    
    return page_data


def _process_extracted_data(all_tables_data: List[List], file_path: str) -> List[str]:
    """
    Обробляє витягнуті дані та шукає кадастрові номери.
    
    Args:
        all_tables_data: Всі дані з таблиць
        file_path: Шлях до файлу для логування
        
    Returns:
        Відсортований список кадастрових номерів
    """
    # Витягуємо другий стовпець
    second_column_data = []
    for row in all_tables_data:
        if row and len(row) > 1:
            second_column_data.append(row[1])
    
    logger.info(f"Знайдено {len(second_column_data)} значень у другому стовпці")
    
    if not second_column_data:
        raise KadastralExtractionError(
            "Не знайдено даних для витягування кадастрових номерів",
            found_count=0,
            expected_format="XXXXXXXXXX:XX:XXX:XXXX"
        )
    
    # Шукаємо кадастрові номери за патерном
    pattern = re.compile(r"^\d{10}:\d{2}:\d{3}:\d{4}$")
    
    valid_numbers = []
    invalid_numbers = []
    
    for value in second_column_data:
        if isinstance(value, str):
            if pattern.match(value):
                valid_numbers.append(value)
            else:
                # Перевіряємо чи це схоже на кадастровий номер
                if re.search(r"\d{10}:\d{2}:\d{3}:\d{4}", str(value)):
                    invalid_numbers.append(value)
    
    # Логуємо результати
    if invalid_numbers:
        logger.warning(f"Знайдено {len(invalid_numbers)} номерів з невірним форматом:")
        for invalid in invalid_numbers[:5]:  # Показуємо перші 5
            logger.warning(f"  - {invalid}")
    
    if not valid_numbers:
        raise KadastralExtractionError(
            "Не знайдено жодного валідного кадастрового номера",
            pattern=pattern.pattern,
            found_count=0
        )
    
    # Видаляємо дублікати та сортуємо
    unique_numbers = sorted(list(set(valid_numbers)))
    
    logger.info(f"Знайдено {len(valid_numbers)} кадастрових номерів")
    logger.info(f"Унікальних номерів: {len(unique_numbers)}")
    
    return unique_numbers


@handle_pdf_errors(reraise_as=DataExtractionError)
def save_to_file(data: List[str], output_file: str):
    """
    Зберігає список рядків у файл з покращеною обробкою помилок.

    Args:
        data (List[str]): Список рядків для збереження.
        output_file (str): Шлях до файлу.
        
    Raises:
        DataExtractionError: При помилках збереження
    """
    output_path = Path(output_file)
    
    # Валідуємо дані
    validate_and_handle(
        lambda x: isinstance(x, list) and len(x) > 0,
        data,
        "Список для збереження не може бути порожнім",
        DataExtractionError
    )
    
    try:
        # Створюємо директорію якщо не існує
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Зберігаємо файл
        with open(output_file, "w", encoding="utf-8") as f:
            f.write("\n".join(data))
            
        logger.info(f"✅ Список з {len(data)} елементів успішно збережено у {output_file}")
        
        # Перевіряємо що файл створився
        if not output_path.exists():
            raise DataExtractionError(
                f"Файл не було створено: {output_file}",
                data_type="file_save",
                actual_value=str(output_path)
            )
            
    except (IOError, OSError) as e:
        raise DataExtractionError(
            f"Помилка при збереженні файлу '{output_file}': {e}",
            data_type="file_save",
            source_element=output_file
        )


def validate_cadastral_number(number: str) -> bool:
    """
    Перевіряє чи є рядок валідним кадастровим номером.
    
    Args:
        number: Рядок для перевірки
        
    Returns:
        True якщо номер валідний
        
    Raises:
        KadastralNumberError: При невалідному номері
    """
    pattern = r"^\d{10}:\d{2}:\d{3}:\d{4}$"
    
    if not isinstance(number, str):
        raise create_kadastral_format_error(str(number), pattern)
    
    if not re.match(pattern, number):
        raise create_kadastral_format_error(number, pattern)
    
    return True