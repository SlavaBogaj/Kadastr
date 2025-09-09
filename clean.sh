#!/bin/bash

# Назва: clean.sh
# Призначення: Скрипт для очищення проєкту від тимчасових файлів, кешу та вказаних папок.
#              Видаляє:
#              - папки .pytest_cache, __pycache__
#              - файли .pyc
#              - файл logs/app.log
#              - папки Cadastr_dowland, final_geojson_output, log, parsed_pdf_data
#              з усім їхнім вмістом

echo "Починаємо очищення проєкту..."

# Визначаємо кореневу директорію скрипта
PROJECT_ROOT="$(dirname "$0")"

# Переходимо в кореневу директорію
cd "$PROJECT_ROOT" || { echo "Помилка: Не вдалося перейти в директорію $PROJECT_ROOT"; exit 1; }

# Лічильник видалених елементів
DELETED_COUNT=0

# 1. Видалення стандартних тимчасових папок та файлів
echo -e "\n[1/4] Пошук та видалення тимчасових папок та файлів..."
for dir in $(find . -type d \( -name ".pytest_cache" -o -name "__pycache__" \)); do
    echo "Видаляємо: $dir"
    rm -rf "$dir"
    ((DELETED_COUNT++))
done

for file in $(find . -type f -name "*.pyc"); do
    echo "Видаляємо: $file"
    rm -f "$file"
    ((DELETED_COUNT++))
done

# 2. Видалення бд-файлу
echo -e "\n[2/4] Пошук та видалення бд-файлу..."
DB_FILE="db/market_data.sqlite"
if [ -f "$DB_FILE" ]; then
    echo "Видаляємо: $DB_FILE"
    rm -f "$DB_FILE"
    ((DELETED_COUNT++))
else
    echo "Файл $DB_FILE не знайдено, пропущено."
fi

# 3. Видалення додаткових папок
echo -e "\n[3/4] Пошук та видалення додаткових папок..."
TARGET_DIRS=("logg")

for dir in "${TARGET_DIRS[@]}"; do
    if [ -d "$dir" ]; then
        echo "Видаляємо папку та весь її вміст: $dir"
        rm -rf "$dir"
        ((DELETED_COUNT++))
    else
        echo "Папка $dir не знайдена, пропущено."
    fi
done

# 4. Видалення лог-файлу
echo -e "\n[4/4] Пошук та видалення лог-файлу..."
LOG_FILE="logg/parser_kadastr_list.log"
if [ -f "$LOG_FILE" ]; then
    echo "Видаляємо: $LOG_FILE"
    rm -f "$LOG_FILE"
    ((DELETED_COUNT++))
else
    echo "Файл $LOG_FILE не знайдено, пропущено."
fi

# 5. Видалення лог-файлу
echo -e "\n[4/4] Пошук та видалення лог-файлу..."
LOG_FILE="kadastr_numbers.txt"
if [ -f "$LOG_FILE" ]; then
    echo "Видаляємо: $LOG_FILE"
    rm -f "$LOG_FILE"
    ((DELETED_COUNT++))
else
    echo "Файл $LOG_FILE не знайдено, пропущено."
fi

# Підсумок
echo -e "\n=== Результати очищення ==="
if [ "$DELETED_COUNT" -gt 0 ]; then
    echo "Видалено $DELETED_COUNT елемент(ів)."
else
    echo "Нічого не було видалено."
fi

# Очікування та очищення термінала (лише якщо запущено в інтерактивному режимі)
if [ -t 1 ]; then
    sleep 1
    clear
fi

exit 0