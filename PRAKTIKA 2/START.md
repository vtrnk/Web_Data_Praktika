
PSTU SPIDER
**Параметры:**
- `--spider pstu2` - обязательный параметр, указывает тип паука
- `--days <число>` - количество дней для поиска новостей (по умолчанию: 7)
- `--keywords <слова>` - ключевые слова для фильтрации (через запятую, опционально)
- `--output <файл>` - имя выходного файла (JSON или CSV, опционально)

**Примечание:** Паук всегда собирает максимум 100 новостей.

**Примеры:**

```bash
# Собрать новости за последние 30 дней (максимум 100 новостей)
py run_spider.py --spider pstu2 --days 30 

# Собрать новости за 7 дней с фильтрацией по ключевым словам
py run_spider.py --spider pstu2 --days 7 --keywords "наука,образование" --output news.json

# Собрать новости в формате CSV
py run_spider.py --spider pstu2 --days 30 --output news.csv
```



Wildberries Spider 
**Параметры:**
- `--spider ecommerce` - обязательный параметр, указывает тип паука
- `--category <категория>` - категория товаров для поиска (по умолчанию: "ноутбуки")
- `--output <файл>` - имя выходного файла (JSON или CSV, опционально)

**Примеры:**

```bash
# Собрать 120 ноутбуков (по умолчанию)
py run_spider.py --spider ecommerce --category "ноутбуки" --output products.json

# Собрать телефоны
py run_spider.py --spider ecommerce --category "телефон" --output phones.json

