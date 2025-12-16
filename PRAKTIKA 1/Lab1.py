# Пример запуска 
# py Lab1.py Data --domain wikipedia.org --limit 3

import argparse
import json
import sys
from urllib.parse import quote_plus

import requests
from warcio.archiveiterator import ArchiveIterator
from bs4 import BeautifulSoup
from datetime import datetime
import pandas as pd
from tqdm import tqdm

CDX_SERVER = "http://index.commoncrawl.org/"
DEFAULT_INDEX = "CC-MAIN-2025-47"
DEFAULT_LIMIT = 10


def parse_arguments():
    # Парсинг аргументов командной строки
    parser = argparse.ArgumentParser(
        description="Поиск по Common Crawl CDX-индексу"
    )
    parser.add_argument(
        "keywords",
        nargs="+",
        help="Ключевые слова для поиска"
    )
    parser.add_argument(
        "--domain",
        help="Фильтр по домену",
        default=None
    )
    parser.add_argument(
        "--limit",
        type=int,
        help=f"Лимит результатов (по умолчанию {DEFAULT_LIMIT})",
        default=DEFAULT_LIMIT
    )
    parser.add_argument(
        "--show-text",
        action="store_true",
        help="Показать фрагмент текста страницы"
    )
    parser.add_argument(
        "--index",
        default=DEFAULT_INDEX,
        help=f"Название индекса Common Crawl (по умолчанию {DEFAULT_INDEX})"
    )
    return parser.parse_args()


def make_session():
    # Простая сессия с user-agent
    session = requests.Session()
    session.headers.update({"user-agent": "commoncrawl-search/1.0 (edu example)"})
    return session


def _query_cdx(session, base_url, search_url, index_name, limit):
    encoded_url = quote_plus(search_url)
    cdx_url = f"{base_url}{index_name}-index?url={encoded_url}&output=json&limit={limit}"
    response = session.get(cdx_url, timeout=30)
    response.raise_for_status()
    return response.text


def search_cdx_index(session, keyword, domain, index_name, limit):
    # Поиск в CDX-индексе Common Crawl
    if domain:
        search_url = f"*.{domain}/*{keyword}*"
    else:
        search_url = f"*{keyword}*"

    try:
        text = _query_cdx(session, CDX_SERVER, search_url, index_name, limit)
    except Exception as e_https:
        print(f"Ошибка при поиске в CDX: {e_https}", file=sys.stderr)
        return []

    records = []
    for line in text.strip().splitlines():
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except Exception as e:
            print(f"Пропуск некорректной строки CDX: {e}", file=sys.stderr)
    return records


def fetch_warc_content(filename, offset, length):
    # Загрузка конкретной WARC-записи
    s3_url = f"https://data.commoncrawl.org/{filename}"
    byte_range = f"bytes={offset}-{offset + length - 1}"
    
    try:
        response = requests.get(
            s3_url,
            headers={
                'Range': byte_range,
                'user-agent': 'commoncrawl-search/1.0 (edu example)'
            },
            stream=True,
            timeout=30
        )
        
        if response.status_code == 206:
            stream = ArchiveIterator(response.raw)
            for warc_record in stream:
                if warc_record.rec_type == 'response':
                    content = warc_record.content_stream().read()
                    return content.decode('utf-8', errors='ignore')
        else:
            print(f"Не удалось загрузить WARC: статус {response.status_code}", file=sys.stderr)
    except Exception as e:
        print(f"Ошибка при загрузке WARC: {e}", file=sys.stderr)
    
    return None


def extract_page_info(html_content, keyword):
    # Извлечение заголовка и текста из HTML
    try:
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Извлечение заголовка
        title = soup.title.string if soup.title else "Нет заголовка"
        if title:
            title = title.strip()[:100]  # Обрезаем длинные заголовки
        
        # Извлечение текста
        text = soup.get_text(separator=' ', strip=True)
        
        # Поиск ключевого слова в тексте
        if keyword.lower() in text.lower():
            idx = text.lower().find(keyword.lower())
            start = max(0, idx - 100)
            end = min(len(text), idx + len(keyword) + 100)
            snippet = text[start:end]
        else:
            snippet = text[:200] if text else "Нет текста"
        
        return title, snippet.replace('\n', ' ').replace('\r', ' ')
    except Exception:
        return "Ошибка парсинга", "Ошибка парсинга"


def format_timestamp(timestamp):
    # Форматирование временной метки
    try:
        dt = datetime.strptime(timestamp, '%Y%m%d%H%M%S')
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except:
        return timestamp


def main():
    # Основная функция
    args = parse_arguments()
    session = make_session()
    
    all_results = []
    
    print(f"Поиск по ключевым словам: {', '.join(args.keywords)}")
    if args.domain:
        print(f"Домен: {args.domain}")
    print(f"Индекс: {args.index}")
    print(f"Лимит: {args.limit}")
    
    # Поиск по каждому ключевому слову
    for keyword in tqdm(args.keywords, desc="Поиск"):
        records = search_cdx_index(
            session=session,
            keyword=keyword,
            domain=args.domain,
            index_name=args.index,
            limit=args.limit,
        )
        
        for record in tqdm(records, desc=f"Обработка '{keyword}'", leave=False):
            result = {
                'URL': record.get('url', 'N/A'),
                'Дата архивации': format_timestamp(record.get('timestamp', '')),
                'Заголовок': 'Не загружено (используйте --show-text)',
                'Фрагмент текста': ''
            }
            
            # Если нужно показать текст, загружаем WARC
            if args.show_text and 'filename' in record and 'offset' in record and 'length' in record:
                html_content = fetch_warc_content(
                    record['filename'],
                    int(record['offset']),
                    int(record['length'])
                )
                
                if html_content:
                    title, snippet = extract_page_info(html_content, keyword)
                    result['Заголовок'] = title
                    result['Фрагмент текста'] = snippet
            
            all_results.append(result)
            
            # Прерываем если достигли лимита
            if len(all_results) >= args.limit:
                break
    
    if len(all_results) == 0:
        print("Результатов не найдено.")
        return
    
    # Вывод результатов
    # Создаем DataFrame вывода
    df = pd.DataFrame(all_results)
    
    # Настраиваем отображение
    pd.set_option('display.max_colwidth', 50)
    pd.set_option('display.width', 120)
    
    print("РЕЗУЛЬТАТЫ ПОИСКА")
    
    # Выводим в виде таблицы
    for idx, row in df.iterrows():
        print(f"\nРезультат {idx + 1}:")
        print(f"  URL: {row['URL']}")
        print(f"  Дата архивации: {row['Дата архивации']}")
        print(f"  Заголовок: {row['Заголовок']}")
        if args.show_text and row['Фрагмент текста']:
            print(f"  Фрагмент текста: {row['Фрагмент текста']}")
        print("-" * 40)
    
    # Сводная информация
    print(f"\nНайдено результатов: {len(df)}")
    
    # Анализ по доменам
    if len(df) > 0:
        print("\nРаспределение по доменам:")
        df['Домен'] = df['URL'].apply(lambda x: x.split('/')[2] if '//' in x else x.split('/')[0])
        domain_counts = df['Домен'].value_counts()
        for domain, count in domain_counts.items():
            print(f"  {domain}: {count}")


if __name__ == "__main__":
    main()