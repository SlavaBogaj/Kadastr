# -- utils/parsers/parser_information_about_the_land_plot.py --
# -- coding: utf-8 --
"""Парсер для витягування даних про земельні ділянки з PDF файлів."""

import json
import pdfplumber
import os
import re
import logging

from utils.utils import kadast_list_dowlands

# Імпортуємо константи
import constants

from utils.errors import (
    PDFError,
    FileProcessingError,
    DataExtractionError,
    handle_pdf_errors,
    pdf_context,
    safe_execute
)


from utils.config.config_manager import load_project_config

# Ініціалізуємо логер
logger = logging.getLogger(__name__)


class LandPlotDataParser:
    """Парсер для витягування даних про земельні ділянки з PDF."""
    
    def __init__(self):
        self.data = self._init_data_structure()
        self.current_owner = None
        self.current_reg_info = None
        self.current_rental = None
        self.in_rental_section = False
        self.next_owner_right_type = None

    def _init_data_structure(self):
        """Ініціалізує структуру даних."""
        return {
            "Відомості про земельну ділянку": {},
            "Нормативна грошова оцінка": {
                "Значення, гривень": None,
                "Дата оцінки земель": None
            },
            "Відомості про державну реєстрацію земельної ділянки": {},
            "Відомості про право власності / право постійного користування": {
                "Інформація про власників (користувачів) земельної ділянки": []
            },
            "Відомості про оренду, суборенду": [],
            "Відомості про обмеження у використанні земельної ділянки": {"Обмеження": []},
            "Земельна ділянка знаходиться в архіві": False
        }

    def _check_archive_status(self, pdf_path):
        """Перевіряє чи знаходиться земельна ділянка в архіві."""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    # Витягуємо весь текст зі сторінки
                    page_text = page.extract_text()
                    if page_text:
                        # Перевіряємо наявність фрази про архів (незалежно від регістру)
                        if "земельна ділянка знаходиться в архіві" in page_text.lower():
                            logger.info("Знайдено позначку про архівний статус земельної ділянки")
                            return True
                        # Додаткова перевірка з різними варіантами написання
                        if re.search(r'земельна\s+ділянка\s+знаходиться\s+в\s+архіві', page_text.lower()):
                            logger.info("Знайдено позначку про архівний статус земельної ділянки (через regex)")
                            return True
                return False
        except Exception as e:
            logger.warning(f"Помилка при перевірці архівного статусу: {e}")
            return False
    
    def _clean_owner_null_values(self, owner):
        """Видаляє null/None значення з об'єкта власника."""
        cleaned_owner = {}
        for key, value in owner.items():
            # Видаляємо поля з None значеннями
            if value is not None:
                cleaned_owner[key] = value
        return cleaned_owner

    def _extract_tables_from_pdf(self, pdf_path):
        """Витягує таблиці з PDF файлу."""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                all_tables = []
                for page in pdf.pages:
                    tables = page.extract_tables()
                    all_tables.extend(tables)
                return all_tables
        except FileNotFoundError:
            raise FileNotFoundError(f"Файл за шляхом '{pdf_path}' не знайдено.")
        except Exception as e:
            raise Exception(f"Виникла помилка під час обробки PDF: {e}")

    def _convert_tables_to_key_value_pairs(self, tables):
        """Конвертує таблиці у пари ключ-значення."""
        flat_data = []
        for table in tables:
            for row in table:
                if not row or not row[0]:
                    continue
                key = str(row[0]).replace('\n', ' ').strip()
                value = str(row[1]).replace('\n', ' ').strip() if len(row) > 1 and row[1] is not None else None
                flat_data.append((key, value))
        return flat_data

    def _process_land_plot_info(self, key, value):
        """Обробляє інформацію про земельну ділянку."""
        info_mapping = {
            "Кадастровий номер": "Кадастровий номер",
            "Адреса зем. ділянки": "Адреса зем. ділянки",
            "Категорія земель": "Категорія земель",
            "Цільове призначення": "Цільове призначення"
        }
        
        for search_key, data_key in info_mapping.items():
            if search_key in key:
                self.data["Відомості про земельну ділянку"][data_key] = value
                return True
        
        # ВИПРАВЛЕНО: Точна перевірка для площі земельної ділянки, виключаючи площі обмежень
        if (key == "Площа" or 
            ("Площа" in key and 
            not self.in_rental_section and 
            "обмеження" not in key.lower() and 
            "оренду" not in key.lower())):
            self.data["Відомості про земельну ділянку"]["Площа"] = value
            return True
        
        return False

    def _process_monetary_evaluation(self, key, value):
        """Обробляє нормативну грошову оцінку."""
        if "Значення, гривень" in key:
            self.data["Нормативна грошова оцінка"]["Значення, гривень"] = value
            return True
        elif "Дата оцінки земель" in key:
            self.data["Нормативна грошова оцінка"]["Дата оцінки земель"] = value
            return True
        return False

    def _process_registration_info(self, key, value):
        """Обробляє відомості про державну реєстрацію."""
        registration_mapping = {
            "Інформація про документацію із землеустрою": "Інформація про документацію із землеустрою",
            "Орган, який зареєстрував земельну ділянку": "Орган, який зареєстрував земельну ділянку",
            "Дата державної реєстрації земельної ділянки": "Дата державної реєстрації земельної ділянки"
        }
        
        for search_key, data_key in registration_mapping.items():
            if search_key in key:
                self.data["Відомості про державну реєстрацію земельної ділянки"][data_key] = value
                return True
        return False

    def _create_new_owner(self, key, value):
        """Створює нового власника."""
        is_individual = key == "Прізвище, ім'я та по батькові"
        owner = {
            "ПІБ" if is_individual else "Найменування": value,
            "Вид права": self.next_owner_right_type,
            "Форма власності": None,
            "Частка у спільній власності": None,
            "Документ, який є підставою для виникнення права": None,
            "Документ, що посвідчує право": None,
            "Відомості про державну реєстрацію речового права на нерухоме майно": [],
            "Вид спільної власності": None
        }
        
        if not is_individual:
            owner["Код ЄДРПОУ"] = None
        
        return owner

    def _finalize_current_owner(self):
        """Завершує обробку поточного власника."""
        if self.current_owner:
            # Очищаємо null значення тільки для власників
            cleaned_owner = self._clean_owner_null_values(self.current_owner)
            if cleaned_owner:  # Додаємо тільки якщо залишилося щось після очищення
                self.data["Відомості про право власності / право постійного користування"]["Інформація про власників (користувачів) земельної ділянки"].append(cleaned_owner)

    def _process_owner_info(self, key, value):
        """Обробляє інформацію про власників."""
        if key in ["Прізвище, ім'я та по батькові", "Найменування"]:
            self._finalize_current_owner()
            self.current_owner = self._create_new_owner(key, value)
            return True

        if not self.current_owner:
            return False

        owner_mapping = {
            "Код ЄДРПОУ": "Код ЄДРПОУ",
            "Форма власності": "Форма власності",
            "Частка у спільній власності": "Частка у спільній власності"
        }

        for search_key, data_key in owner_mapping.items():
            if key == search_key:
                if search_key == "Код ЄДРПОУ" and "Найменування" not in self.current_owner:
                    return False
                if search_key == "Вид спільної власності" and value in [None, "None", ""]:
                    return True
                self.current_owner[data_key] = value
                return True

        if key.startswith("Документ, який є підставою"):
            self.current_owner["Документ, який є підставою для виникнення права"] = value
            return True
        elif key.startswith("Документ, що посвідчує право"):
            self.current_owner["Документ, що посвідчує право"] = value
            return True

        return self._process_owner_registration(key, value)

    def _process_owner_registration(self, key, value):
        """Обробляє реєстраційні дані власника."""
        if key == "Дата державної реєстрації речового права на нерухоме майно":
            self.current_reg_info = {"Дата державної реєстрації речового права на нерухоме майно": value}
            self.current_owner["Відомості про державну реєстрацію речового права на нерухоме майно"].append(self.current_reg_info)
            return True
        
        if self.current_reg_info:
            reg_mapping = {
                "Реєстраційний номер земельної ділянки у Державному реєстрі прав": "Реєстраційний номер земельної ділянки у Державному реєстрі прав",
                "Відомості про орган державної реєстрації прав": "Відомості про орган державної реєстрації прав"
            }
            
            if key in reg_mapping:
                self.current_reg_info[reg_mapping[key]] = value
                return True
        
        return False

    def _create_new_rental(self):
        """Створює новий договір оренди."""
        return {
            "Найменування": None,
            "Код ЄДРПОУ": None,
            "Площа земельної ділянки, переданої в оренду": None,
            "Орган, що здійснив державну реєстрацію речового права": None,
            "Дата державної реєстрації речового права": None,
            "Строк дії речового права": None
        }

    def _process_rental_info(self, key, value):
        """Обробляє інформацію про оренду."""
        if not self.in_rental_section:
            return False

        if key == "Орендар" or (self.current_rental is None and key == "Прізвище, ім'я та по батькові/ Найменування"):
            if self.current_rental:
                # Додаємо оренду без очищення null значень
                if any(self.current_rental.values()):
                    self.data["Відомості про оренду, суборенду"].append(self.current_rental)
            self.current_rental = self._create_new_rental()

        if self.current_rental:
            rental_mapping = {
                "Прізвище, ім'я та по батькові/ Найменування": "Найменування",
                "Код ЄДРПОУ": "Код ЄДРПОУ",
                "Площа земельної ділянки, переданої в оренду": "Площа земельної ділянки, переданої в оренду",
                "Орган, що здійснив державну реєстрацію речового права": "Орган, що здійснив державну реєстрацію речового права",
                "Дата державної реєстрації речового права": "Дата державної реєстрації речового права",
                "Строк дії речового права": "Строк дії речового права"
            }
            
            if key in rental_mapping:
                self.current_rental[rental_mapping[key]] = value
        
        return True

    def _process_restrictions(self, key, value):
        """Обробляє обмеження у використанні."""
        # Перевірка на початок нового обмеження
        if "Вид обмеження у використанні земельної ділянки" == key and value != 'None':
            current_restriction = {
                "Вид обмеження": value,
                "Площа": None,
                "Підстава для виникнення": None,
                "Дата державної реєстрації": "",
                "Строк дії": "безстроково"
            }
            self.data["Відомості про обмеження у використанні земельної ділянки"]["Обмеження"].append(current_restriction)
            return True
        
        # Обробка деталей існуючого обмеження
        if self.data["Відомості про обмеження у використанні земельної ділянки"]["Обмеження"]:
            current_restriction = self.data["Відомості про обмеження у використанні земельної ділянки"]["Обмеження"][-1]
            
            # Обробка площі
            if "Площа земельної ділянки (її частини), на яку поширюється дія обмеження" == key:
                if value and value.strip() and value.strip().lower() not in ['none', '']:
                    # Очищення та конвертація значення площі
                    cleaned_value = value.replace(',', '.').strip()
                    try:
                        float(cleaned_value)  # Перевірка чи є числом
                        current_restriction["Площа"] = cleaned_value
                    except ValueError:
                        pass
                return True
                
            # Обробка підстави виникнення
            elif "Підстава для виникнення обмеження у використанні земельної ділянки" == key:
                if value and value != 'None':
                    current_restriction["Підстава для виникнення"] = value
                return True
                
            # Обробка дати реєстрації
            elif "Дата державної реєстрації обмеження" == key:
                current_restriction["Дата державної реєстрації"] = value if value else ""
                return True
                
            # Обробка строку дії
            elif "Строк дії обмеження" == key:
                current_restriction["Строк дії"] = value if value and value != 'None' else "безстроково"
                return True
        
        return False

    def _process_key_value_pair(self, key, value):
        """Обробляє одну пару ключ-значення."""
        # Визначення секцій
        if key == "Відомості про оренду, суборенду":
            self.in_rental_section = True
            return

        if key == "Вид права":
            self.next_owner_right_type = value
            return

        # ВАЖЛИВО: обробляємо обмеження ПЕРШИМИ, щоб вони не конфліктували з іншими методами
        if self._process_restrictions(key, value):
            return
            
        # Потім обробляємо інші типи даних
        processors = [
            self._process_rental_info,
            self._process_land_plot_info,  # Тепер з виправленою логікою площі
            self._process_monetary_evaluation,
            self._process_registration_info,
            self._process_owner_info,
        ]

        for processor in processors:
            if processor(key, value):
                break

    def _finalize_data(self):
        """Завершує обробку даних."""
        # Завершуємо обробку останнього власника
        self._finalize_current_owner()

        # Додаємо останній договір оренди
        if self.current_rental and any(self.current_rental.values()):
            self.data["Відомості про оренду, суборенду"].append(self.current_rental)

        # Видаляємо порожні секції
        sections_to_remove = []
        for section, content in self.data.items():
            if section == "Земельна ділянка знаходиться в архіві":
                continue
            if isinstance(content, dict) and not any(content.values()):
                sections_to_remove.append(section)
            elif isinstance(content, list) and not content:
                sections_to_remove.append(section)
        
        for section in sections_to_remove:
            del self.data[section]

    def _save_to_json(self, output_path):
        """Зберігає дані у JSON файл."""
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=4)
            logger.info(f"Дані успішно збережено у файл '{output_path}'")
        except Exception as e:
            raise Exception(f"Помилка при збереженні JSON-файлу: {e}")

    def parse_pdf(self, pdf_path, output_json_path):
        """Основний метод для парсингу PDF."""
        self.data["Земельна ділянка знаходиться в архіві"] = self._check_archive_status(pdf_path)
        # Витягуємо таблиці з PDF
        tables = self._extract_tables_from_pdf(pdf_path)
        
        # Конвертуємо у пари ключ-значення
        key_value_pairs = self._convert_tables_to_key_value_pairs(tables)
        
        # Обробляємо кожну пару
        for key, value in key_value_pairs:
            self._process_key_value_pair(key, value)
        
        # Завершуємо обробку
        self._finalize_data()
        
        # Зберігаємо результат
        self._save_to_json(output_json_path)


@handle_pdf_errors()
def parse_pdf_repaired(pdf_path, output_json_path):
    """
    Парсить PDF-файл, витягуючи дані з таблиць, і зберігає їх у JSON-файл.
    Використовує об'єктно-орієнтований підхід для кращої організації коду.
    """
    parser = LandPlotDataParser()
    parser.parse_pdf(pdf_path, output_json_path)




@handle_pdf_errors()
def process_all_land_files(flag_debug: bool = True):
    """
    Обробляє всі PDF файли з інформацією про земельні ділянки.
    
    Args:
        flag_debug: флаг для додаткового логування
    """
    # Завантажуємо список кадастрових номерів
    kadast_list = kadast_list_dowlands(constants.DATA_FILE_KADASTR_LIST)
    
    # Створюємо директорію для результатів якщо не існує
    output_dir = constants.DATA_DIR_RESULT / "land_info"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    logger.info(f"Обробка {len(kadast_list)} кадастрових номерів...")
    logger.info(f"Debug режим: {'Увімкнено' if flag_debug else 'Вимкнено'}")
    logger.info("=" * 60 + "\n")
    
    results = {}
    
    for kadast_number in kadast_list:
        folder_path = constants.DATA_DIR_RAW / kadast_number
        
        if not folder_path.exists():
            logger.warning(f"Папка не знайдена: {folder_path}")
            continue
            
        logger.info(f"Обробка кадастрового номера: {kadast_number}")
        logger.info(f"Шлях до папки: {folder_path}")
        logger.info("-" * 60)
        
        # Шукаємо PDF файл з шаблоном LI_*.pdf
        pdf_files = list(folder_path.glob("LI_*.pdf"))
        
        if not pdf_files:
            logger.warning(f"PDF файл не знайдено в папці: {folder_path}")
            continue
            
        pdf_path = pdf_files[0]  # Беремо перший знайдений файл
        json_path = output_dir / f"{kadast_number}.json"
        
        try:
            with pdf_context(str(pdf_path)):
                logger.info(f"Обробка файлу: {pdf_path}")
                parse_pdf_repaired(pdf_path, json_path)
                logger.info(f"✅ Успішно оброблено файл для {kadast_number}")
                
                # Завантажуємо результат для повернення
                with open(json_path, 'r', encoding='utf-8') as f:
                    results[kadast_number] = json.load(f)
                    
        except Exception as e:
            logger.error(f"❌ Помилка при обробці {kadast_number}: {str(e)}")
            continue
            
        logger.info("=" * 60 + "\n")
    
    return results