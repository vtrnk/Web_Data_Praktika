import scrapy
from datetime import datetime, timedelta
import re

class PstuSpider(scrapy.Spider):
    name = 'pstu2'
    allowed_domains = ['pstu.ru']
    
    def __init__(self, keywords=None, days=30, max_news=100, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.keywords = []
        if keywords:
            self.keywords = [kw.strip().lower() for kw in keywords.split(',')]
        
        self.days = int(days)
        self.max_news = int(max_news)
        self.min_date = datetime.now() - timedelta(days=self.days)
        self.start_urls = ['https://pstu.ru/news/current/?p=1']
        
        # Счетчики и флаги
        self.news_count = 0
        self.has_older_news = True  # Флаг для остановки пагинации
        self.logger.info(f"Паук инициализирован. Ключевые слова: {self.keywords}, дней: {self.days}, максимум новостей: {self.max_news}")
        
    def parse(self, response):
        # Парсим список новостей
        
        # Ищем основной контейнер с новостями (class="news")
        news_container = response.css('div.news')
        if not news_container:
            self.logger.warning(f"Контейнер новостей не найден на {response.url}")
            self.has_older_news = False
            return
        
        # Извлекаем все новости из контейнера
        news_items = news_container.css('div.news_item')
        
        # Если новостей нет - останавливаемся
        if not news_items:
            self.logger.info(f"Новости не найдены на странице {response.url}")
            self.has_older_news = False
            return
        
        page_has_recent_news = False  # Флаг, есть ли на странице новости за нужный период
        news_on_page = 0  # Счетчик новостей на текущей странице
        
        for news in news_items:
            # Останавливаемся, если собрали достаточно новостей
            if self.news_count >= self.max_news:
                self.logger.info(f"Достигнут лимит в {self.max_news} новостей")
                self.has_older_news = False
                return
            
            # Извлекаем базовые данные
            title = news.css('div.title::text').get()
            date_str = news.css('div.date::text').get()
            url = response.urljoin(news.css('a::attr(href)').get())
            
            # Пропускаем если нет нужных данных
            if not all([title, date_str, url]):
                continue
            
            # Парсим дату
            try:
                day, month, year = date_str.split('.')
                if len(year) == 2:
                    year = f'20{year}'
                news_date = datetime.strptime(f'{day}.{month}.{year}', '%d.%m.%Y')
            except Exception as e:
                self.logger.debug(f"Ошибка парсинга даты '{date_str}': {e}")
                continue
            
            # Если новость слишком старая - пропускаем и отмечаем
            if news_date < self.min_date:
                continue
            
            # Проверка по ключевым словам в заголовке
            
            title_has_keywords = False
            if self.keywords:
                title_lower = title.lower()
                title_has_keywords = any(kw in title_lower for kw in self.keywords)
            
            page_has_recent_news = True
            news_on_page += 1
            
            # Всегда переходим на страницу новости для полной проверки текста
            yield scrapy.Request(
                url=url,
                callback=self.parse_article,
                meta={
                    'title': title.strip(),
                    'date': news_date.strftime('%Y-%m-%d'),
                    'url': url,
                    'title_has_keywords': title_has_keywords  # Передаем информацию о ключевых словах в заголовке
                },
                priority=10
            )
        
        self.logger.info(f"На странице {response.url} найдено {news_on_page} свежих новостей (всего новостей: {len(news_items)})")
        
        # Пагинация: следующая страница (только если на текущей были свежие новости и пагинация еще работает)
        if page_has_recent_news and self.has_older_news:
            # Определяем текущий номер страницы
            if '=' in response.url:
                current_p = int(response.url.split('=')[-1])
            else:
                current_p = 1  # Первая страница без параметра p
            
            # Следующая страница идет с шагом в 9 (p=1 → p=10 → p=19 ...)
            next_p = current_p + 9
            next_url = f'https://pstu.ru/news/current/?p={next_p}'
            
            self.logger.info(f"Переход на следующую страницу: {next_url} (шаг пагинации: 9)")
            
            # Переходим на следующую страницу 
            yield scrapy.Request(next_url, callback=self.parse, priority=1)
        else:
            self.has_older_news = False
            if not page_has_recent_news:
                self.logger.info(f"Пагинация остановлена: нет свежих новостей на странице {response.url}")
            else:
                self.logger.info(f"Пагинация остановлена: достигнут предел или флаг has_older_news=False")
    
    def parse_article(self, response):
        # Парсим статью
        
        # Извлекаем текст из div.text
        text_div = response.css('div.text')
        if not text_div:
            self.logger.warning(f"Текст не найден для: {response.meta['title'][:50]}...")
            return
        
        # Получаем весь текст
        text = ' '.join(text_div.css('::text').getall()).strip()
        
        # Очистка от лишних пробелов
        text = re.sub(r'\s+', ' ', text)
        
        # Проверяем наличие ключевых слов в заголовке или тексте
        found_keywords = []
        article_has_keywords = False
        
        if self.keywords:
            # Используем результат проверки заголовка из meta (уже проверен в parse())
            title_has_keywords = response.meta.get('title_has_keywords', False)
            
            # Проверяем ключевые слова в тексте
            text_lower = text.lower()
            
            # Ищем ключевые слова в тексте
            for kw in self.keywords:
                if kw in text_lower:
                    found_keywords.append(kw)
                    article_has_keywords = True
            
            # Если ключевые слова найдены в заголовке, добавляем их в found_keywords
            if title_has_keywords:
                for kw in self.keywords:
                    if kw in response.meta['title'].lower() and kw not in found_keywords:
                        found_keywords.append(kw)
                article_has_keywords = True
            
            # Если ключевые слова заданы, но не найдены ни в заголовке, ни в тексте - пропускаем статью
            if not article_has_keywords:
                self.logger.debug(f"Пропускаем статью: ключевые слова не найдены ни в заголовке, ни в тексте")
                return
        else:
            # Если ключевые слова не заданы, собираем все статьи
            article_has_keywords = True
        
        # Увеличиваем счетчик только если статья содержит ключевые слова (или если ключевые слова не заданы)
        self.news_count += 1
        
        # Выводим текущий счет
        self.logger.info(f"Собрано новостей: {self.news_count}/{self.max_news} - {response.meta['title'][:50]}...")
        
        # Возвращаем только нужные поля
        yield {
            'title': response.meta['title'],
            'url': response.meta['url'],
            'date': response.meta['date'],
            'text': text,
            'keywords': found_keywords
        }
    
    def closed(self, reason):
        # Вызывается при завершении работы паука
        self.logger.info(f"ПАУК ЗАВЕРШИЛ РАБОТУ")
        self.logger.info(f"Причина: {reason}")
        self.logger.info(f"ИТОГО СОБРАНО НОВОСТЕЙ: {self.news_count}")
    