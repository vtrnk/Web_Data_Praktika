#!/usr/bin/env python
# Скрипт для запуска пауков Scrapy с различными параметрами
import argparse
import sys
import os
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from web_scraper.settings import ECOMMERCE_SETTINGS, PSTU2_SETTINGS, get_feeds_config



def run_ecommerce_spider(category=None, output=None):
    # Запуск паука для e-commerce (Wildberries)
    settings = get_project_settings()
    
    # Применяем настройки из settings.py
    for key, value in ECOMMERCE_SETTINGS.items():
        settings.set(key, value)
    
    # Настройка вывода
    output_file = output or "wildberries_products.json"
    settings.set("FEEDS", get_feeds_config(output_file))
    
    process = CrawlerProcess(settings)
    process.crawl(
        "wildberries",
        category=category or "ноутбуки",
        max_items=120
    )
    process.start()

def run_pstu2_spider(keywords=None, days=30, output=None):
    # Запуск паука для ПНИПУ
    settings = get_project_settings()
    
    # Применяем настройки из settings.py
    for key, value in PSTU2_SETTINGS.items():
        settings.set(key, value)
    
    # Настройка вывода
    output_file = output or "pstu_news.json"
    settings.set("FEEDS", get_feeds_config(output_file))
    
    process = CrawlerProcess(settings)
    process.crawl(
        "pstu2",  
        keywords=keywords,
        days=days,
        max_news=100
    )
    process.start()

def main():
    parser = argparse.ArgumentParser(
        description="Запуск пауков Scrapy для сбора веб-данных",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Примеры использования:"
    )
    
    parser.add_argument(
        "--spider",
        required=True,
        choices=["pstu2", "ecommerce"],
        help="Тип паука для запуска"
    )
    
    parser.add_argument(
        "--keywords",
        help="Ключевые слова для поиска (через запятую)"
    )
    
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Количество дней для поиска новостей (по умолчанию: 7)"
    )
    
    # Параметры для ecommerce spider
    parser.add_argument(
        "--category",
        help="Категория товаров для поиска"
    )
    
    # Общие параметры
    parser.add_argument(
        "--output",
        help="Имя выходного файла (JSON или CSV)"
    )

    
    args = parser.parse_args()
    
    if args.spider == "pstu2":
        run_pstu2_spider(
            keywords=args.keywords,
            days=args.days,
            output=args.output
        )
    
    elif args.spider == "ecommerce":
        run_ecommerce_spider(
            category=args.category,
            output=args.output
        )

if __name__ == "__main__":
    main()

