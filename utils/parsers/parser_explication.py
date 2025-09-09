# utils/parsers/parser_explication.py
# -*- coding: utf-8 -*-
"""
Універсальний парсер експлікації земельних угідь з НКС
Обробляє структуру таблиць експлікації та зберігає результати в JSON
"""

from bs4 import BeautifulSoup
import logging
import re
import json
import pandas as pd
from typing import Dict, List, Union
from dataclasses import dataclass, asdict

from utils.utils import kadast_list_dowlands

# Імпортуємо константи
import constants

from utils.errors import (
    HTMLParsingError,
    AreaExtractionError,
    CategoryExtractionError,
    AreaMismatchError,
    ExplicationFormatError,
    TableNotFoundError,
    handle_html_errors,
    html_context,
    safe_execute,
    create_area_mismatch_error,
    validate_and_handle
)
from utils.config.config_manager import load_project_config

# Ініціалізуємо логер
logger = logging.getLogger(__name__)


@dataclass
class LandCategory:
    """Датаклас для угідь земель"""

    position: int
    category_name: str
    area: float
    area_unit: str = "га"


@dataclass
class ExplicationData:
    """Структура даних експлікації земельних угідь"""

    total_area: float
    categories: List[LandCategory]
    raw_table_data: List[List[str]]
    parsing_info: Dict[str, Union[str, int]]

    def to_dataframe(self) -> pd.DataFrame:
        """Конвертує дані в pandas DataFrame"""
        if not self.categories:
            return pd.DataFrame()

        return pd.DataFrame([asdict(cat) for cat in self.categories])

    def get_summary(self) -> Dict[str, Union[float, int]]:
        """Повертає підсумкову інформацію"""
        total_parsed = sum(cat.area for cat in self.categories)
        return {
            "total_area_declared": self.total_area,
            "total_area_parsed": round(total_parsed, 4),
            "categories_count": len(self.categories),
            "difference": round(abs(self.total_area - total_parsed), 4),
            "coverage_percent": round(
                (total_parsed / self.total_area * 100) if self.total_area > 0 else 0, 2
            ),
        }

    def to_json_dict(self, flag_debug: bool = True) -> Dict:
        """Конвертує дані в словник для JSON з урахуванням флагу debug"""
        result = {
            "total_area": self.total_area,
            "categories": [asdict(cat) for cat in self.categories],
        }

        if flag_debug:
            result["raw_table_data"] = self.raw_table_data
            result["parsing_info"] = self.parsing_info

        return result


class FixedExplicationParser:
    """Універсальний парсер для таблиць експлікації"""

    def __init__(self, flag_debug: bool = True):
        self.soup = None
        self.debug = True
        self.flag_debug = flag_debug
        self.raw_table_data = []

    def parse_html(self, html_content: str) -> ExplicationData:
        """
        Парсить HTML контент і витягає дані експлікації
        """
        self.soup = BeautifulSoup(html_content, "html.parser")

        # Спочатку шукаємо модальне вікно
        modal = self.soup.find("div", id="showExplicationOfLandsDialog")
        if modal:
            table = modal.find("table", class_="table table-bordered")
            if table:
                return self._parse_table(table, "modal")

        # Якщо модального вікна немає, шукаємо основні таблиці
        tables = self.soup.find_all("table", class_="table table-bordered")
        for i, table in enumerate(tables):
            if self._is_explication_table(table):
                return self._parse_table(table, f"main_table_{i}")

        raise ValueError("Таблицю експлікації не знайдено")

    def _is_explication_table(self, table) -> bool:
        """Перевіряє, чи є таблиця таблицею експлікації"""
        text_content = table.get_text().lower()
        indicators = [
            "всього земель",
            "площа земельної ділянки",
            "земельними угіддями",
            "експлікація",
        ]
        return any(indicator in text_content for indicator in indicators)

    def _parse_table(self, table, source: str) -> ExplicationData:
        """Виправлений парсер таблиці експлікації"""
        rows = table.find_all("tr")
        self.raw_table_data = []

        # Збираємо всі дані з таблиці
        for row in rows:
            cells = row.find_all(["td", "th"])
            row_data = []
            for cell in cells:
                text = (
                    cell.get_text(strip=True).replace("\xa0", " ").replace("&nbsp;", "")
                )
                text = re.sub(r"\s+", " ", text)  # Нормалізуємо пробіли
                row_data.append(text)
            if row_data:
                self.raw_table_data.append(row_data)

        # Витягуємо загальну площу
        total_area = self._extract_total_area(self.raw_table_data)

        # Витягуємо угіддя
        categories = self._extract_categories(self.raw_table_data)

        parsing_info = {
            "source": source,
            "rows_count": len(self.raw_table_data),
            "categories_found": len(categories),
            "total_area_found": total_area > 0,
        }

        return ExplicationData(
            total_area=total_area,
            categories=categories,
            raw_table_data=self.raw_table_data,
            parsing_info=parsing_info,
        )

    def _extract_total_area(self, raw_data: List[List[str]]) -> float:
        """Витягує загальну площу з таблиці"""
        for row in raw_data:
            for cell in row:
                # Шукаємо комірку з площею земельної ділянки
                if "площа земельної ділянки" in cell.lower():
                    # Витягуємо число з цієї комірки
                    numbers = re.findall(r"(\d+\.?\d*)", cell)
                    if numbers:
                        # Беремо найбільше число (зазвичай це загальна площа)
                        return float(max(numbers, key=lambda x: float(x)))

        # Якщо не знайшли в основній комірці, шукаємо в останньому рядку
        if raw_data:
            last_row = raw_data[-1]
            for cell in last_row:
                numbers = re.findall(r"(\d+\.?\d+)", cell)
                if numbers:
                    areas = [
                        float(num) for num in numbers if 0.0001 <= float(num) <= 10000
                    ]
                    if areas:
                        return max(areas)

        return 0.0

    def _extract_categories(self, raw_data: List[List[str]]) -> List[LandCategory]:
        """Витягує угіддя з багатоколонкових таблиць"""
        categories = []

        if len(raw_data) < 4:
            return categories

        # Аналізуємо структуру таблиці експлікації НКС
        # Знаходимо рядки з назвами угідь та відповідні їм площі

        # Шукаємо всі рядки з назвами угідь (довгий текст, не числа)
        category_rows = []
        for i, row in enumerate(raw_data):
            if any(self._is_category_name(cell) for cell in row):
                category_rows.append(i)

        if self.debug:
            logger.info(f"Знайдено рядків з угіддями: {len(category_rows)}")
            logger.info(f"Індекси рядків з угіддями: {category_rows}")

        # Для кожного рядка з угіддями знаходимо відповідні площі
        position = 1

        for cat_row_idx in category_rows:
            if cat_row_idx >= len(raw_data):
                continue

            category_row = raw_data[cat_row_idx]
            category_names = []

            # Збираємо всі назви угідь з цього рядка
            for cell in category_row:
                if self._is_category_name(cell):
                    category_names.append(cell)

            # Шукаємо відповідні площі в наступних рядках
            areas = []
            # Зазвичай після рядка з назвами йде рядок з номерами, а потім з площами
            for next_offset in range(1, 4):  # Шукаємо в наступних 3 рядках
                next_row_idx = cat_row_idx + next_offset
                if next_row_idx < len(raw_data):
                    next_row = raw_data[next_row_idx]
                    row_areas = self._extract_areas_from_row(next_row)
                    if row_areas:
                        areas = row_areas
                        break

            if self.debug:
                logger.info(f"Рядок {cat_row_idx}: назви = {category_names}")
                logger.info(f"Відповідні площі: {areas}")

            # Створюємо угіддя, зіставляючи назви з площами
            min_len = min(len(category_names), len(areas))
            for i in range(min_len):
                categories.append(
                    LandCategory(
                        position=position,
                        category_name=category_names[i],
                        area=areas[i],
                    )
                )
                position += 1

            # Якщо площ більше ніж назв, створюємо категорії з загальною назвою
            if len(areas) > len(category_names) and category_names:
                base_name = category_names[0] if category_names else "Земельні угіддя"
                for i in range(len(category_names), len(areas)):
                    categories.append(
                        LandCategory(
                            position=position,
                            category_name=f"{base_name} ({i+1})",
                            area=areas[i],
                        )
                    )
                    position += 1

        return categories

    def _extract_areas_from_row(self, row: List[str]) -> List[float]:
        """Витягує площі з рядка, ігноруючи загальну площу"""
        areas = []

        for cell in row:
            # Пропускаємо комірки з текстом "Площа земельної ділянки"
            if "площа земельної ділянки" in cell.lower():
                continue

            # Шукаємо десяткові дроби (площі)
            numbers = re.findall(r"(\d+\.\d+)", cell)
            for num_str in numbers:
                area = float(num_str)
                if 0.0001 <= area:  # Межі для площі в га
                    areas.append(area)

        return areas

    @staticmethod
    def load_land_keywords() -> list[str]:
        """Завантажує перелік ключових слів для угідь земель"""
        keywords = []
        for fname in [constants.FILE_EXPLICATION_OLD, constants.FILE_EXPLICATION_NEW]:
            path = constants.DATA_DIR_LAND_CLASSIFIER / fname
            if path.exists():
                with open(path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip().lower()
                        if line:
                            keywords.append(line)
        # прибираємо дублікати, зберігаючи порядок
        return list(dict.fromkeys(keywords))

    def _is_category_name(self, text: str) -> bool:
        """Перевіряє, чи є текст назвою угіддя"""
        text = text.strip()

        # Порожній текст або занадто короткий
        if len(text) < 2:
            return False

        text_lower = text.lower()

        # Ігноруємо службові тексти
        if "всього земель" in text_lower:
            return False
        if "у тому числі" in text_lower:
            return False
        if "площа земельної ділянки" in text_lower:
            return False

        # Ігноруємо чисто числові значення та номери колонок
        if re.match(r"^\d+$", text):
            return False

        # Ігноруємо дуже короткі числа та порожні комірки
        if re.match(r"^\d{1,2}$", text):
            return False

        # Ігноруємо десяткові дроби (це площі)
        if re.match(r"^\d+\.\d+$", text):
            return False

        # Завантажуємо ключові слова з файлів
        land_keywords = FixedExplicationParser.load_land_keywords()

        # Якщо текст містить ключові слова, це угіддя
        if any(keyword in text_lower for keyword in land_keywords):
            return True

        # Якщо це довгий текст (більше 10 символів) і не число, ймовірно це угіддя
        if len(text) > 10 and not text.replace(".", "").replace(",", "").isdigit():
            return True

        return False

    def to_json(self, data: ExplicationData, indent: int = 2) -> str:
        """Конвертує дані в JSON формат з урахуванням флагу debug"""
        json_dict = data.to_json_dict(self.flag_debug)
        return json.dumps(json_dict, ensure_ascii=False, indent=indent)

    def print_detailed_analysis(self, data: ExplicationData):
        """Виводить детальний аналіз з точним відображенням покриття"""
        logger.info("=== ДЕТАЛЬНИЙ АНАЛІЗ ===")
        summary = data.get_summary()

        # Встановлюємо толерантність
        TOLERANCE = 0.0000

        logger.info(f"Загальна площа (заявлена): {data.total_area} га")
        logger.info(f"Загальна площа (розпарсена): {summary['total_area_parsed']} га")

        # Обчислюємо точне покриття для відображення
        if data.total_area > 0:
            exact_coverage = (summary["total_area_parsed"] / data.total_area) * 100

            # Вибираємо формат відображення залежно від точності
            if summary["difference"] == 0:
                coverage_display = "100.0%"
            elif exact_coverage >= 99.999:
                coverage_display = f"{exact_coverage:.2f}% (≈100%)"
            else:
                coverage_display = f"{exact_coverage:.2f}%"
        else:
            coverage_display = "0%"

        # Логіка з урахуванням толерантності
        if summary["difference"] > TOLERANCE:
            logger.warning(f"Різниця: {summary['difference']} га")
            logger.warning(f"Покриття: {coverage_display}")
            logger.warning(
                f"⚠️ УВАГА: Різниця {summary['difference']} га перевищує допустиму толерантність ({TOLERANCE} га)"
            )
        elif summary["difference"] > 0:
            logger.info(f"Різниця: {summary['difference']} га (в межах толерантності)")
            logger.info(f"Покриття: {coverage_display}")
            logger.info("✅ Парсинг виконано з мінімальними відхиленнями")
        else:
            logger.info(f"Різниця: {summary['difference']} га")
            logger.info(f"Покриття: {coverage_display}")
            logger.info("✅ Парсинг виконано повністю")

        logger.info(f"Кількість категорій: {summary['categories_count']}")

        logger.info("=== ВСІ КАТЕГОРІЇ ===")
        total_check = 0
        for cat in data.categories:
            logger.info(f"{cat.position:2d}: {cat.area:8.4f} га - {cat.category_name}")
            total_check += cat.area

        logger.info(f"Перевірка суми: {total_check:.4f} га")

    def print_debug_info(self, data: ExplicationData):
        """Виводить налагоджувальну інформацію"""
        logger.info("=== НАЛАГОДЖУВАЛЬНА ІНФОРМАЦІЯ ===")
        logger.info(f"Джерело: {data.parsing_info.get('source', 'невідоме')}")
        logger.info(f"Рядків в таблиці: {data.parsing_info.get('rows_count', 0)}")
        logger.info(
            f"Знайдено категорій: {data.parsing_info.get('categories_found', 0)}"
        )
        logger.info(
            f"Загальна площа знайдена: {data.parsing_info.get('total_area_found', False)}"
        )

        logger.info("=== СИРІ ДАНІ (всі рядки) ===")
        for i, row in enumerate(data.raw_table_data):
            non_empty_cells = [cell for cell in row if cell.strip()]
            if non_empty_cells:  # Показуємо тільки рядки з даними
                logger.info(f"Рядок {i+1}: {non_empty_cells}")


def main(path: str, kadast_number: str, flag_debug: bool = True):
    """
    Парсить HTML файл та зберігає результат у JSON

    Args:
        path: шлях до HTML файлу
        kadast_number: кадастровий номер для імені JSON файлу
        flag_debug: флаг для збереження додаткових даних у JSON
    """
    parser = FixedExplicationParser(flag_debug=flag_debug)

    try:
        with open(path, "r", encoding="utf-8") as f:
            html_content = f.read()

        # Парсимо дані
        data = parser.parse_html(html_content)

        # Отримуємо FLAG_DEBUG з конфігурації
        config = load_project_config()
        flag_debug_from_config = config.get("FLAG_DEBUG", True)

        # Виводимо аналіз
        if flag_debug_from_config:
            parser.print_detailed_analysis(data)
            if parser.debug:
                parser.print_debug_info(data)
        
        # Створюємо директорію, якщо вона не існує
        json_dir = constants.EXPLICATION_DIR
        json_dir.mkdir(parents=True, exist_ok=True)
        
        # Зберігаємо у JSON файл
        json_filename = constants.EXPLICATION_DIR / f"{kadast_number}.json"
        json_content = parser.to_json(data)

        with open(json_filename, "w", encoding="utf-8") as json_file:
            json_file.write(json_content)

        logger.info(f"✅ Результат збережено в файл: {json_filename}")
        logger.info(f"Debug режим: {'Увімкнено' if flag_debug else 'Вимкнено'}")

        return data

    except Exception as e:
        logger.error(f"❌ Помилка при обробці {kadast_number}: {e}")
        return None


def process_all_files(flag_debug: bool = True):
    """
    Обробляє всі файли з kadast_list

    Args:
        flag_debug: флаг для збереження додаткових даних у JSON
    """
    kadast_list = kadast_list_dowlands(constants.DATA_FILE_KADASTR_LIST)

    # Створюємо список шляхів до файлів
    base_path = constants.DATA_DIR_RAW
    results = {}

    logger.info(f"Обробка {len(kadast_list)} файлів...")
    logger.info(f"Debug режим: {'Увімкнено' if flag_debug else 'Вимкнено'}")
    logger.info("=" * 60 + "\n")

    for kadast_number in kadast_list:
        file_path = f"{base_path}/{kadast_number}/НКС _ Земельні ділянки.htm"

        logger.info(f"Парсинг файлу для кадастрового номера: {kadast_number}")
        logger.info(f"Шлях: {file_path}")
        logger.info("-" * 60)

        # Обробляємо файл та зберігаємо результат
        result = main(file_path, kadast_number, flag_debug)
        if result:
            results[kadast_number] = result

        logger.info("=" * 60 + "\n")

    return results