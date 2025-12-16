# Паук для сбора данных с Wildberries с использованием Playwright
# для обработки динамического контента
import scrapy
from scrapy_playwright.page import PageMethod
import re
import random
from urllib.parse import quote


class WildberriesSpider(scrapy.Spider):
    name = 'wildberries'
    allowed_domains = ['wildberries.ru', 'www.wildberries.ru']
    
    def __init__(self, category=None, max_items=100, *args, **kwargs):
        super(WildberriesSpider, self).__init__(*args, **kwargs)
        self.category = category or "ноутбуки"
        self.max_items = int(max_items) if max_items else 100
        self.collected_count = 0
        self.page_num = 1
        self.failed_pages = {}  # Счетчик неудачных попыток для каждой страницы
        
        # Базовый URL для поиска
        self.base_search_url = "https://www.wildberries.ru/catalog/0/search.aspx"
        
        # User-Agent
        self.user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        
        self.logger.info(f"Паук инициализирован. Категория: {self.category}, Максимум товаров: {self.max_items}")
    
    def get_random_delay(self, min_ms=1500, max_ms=3500):
        # Получить случайную задержку в миллисекундах
        return random.randint(min_ms, max_ms)
    
    def create_browser_context(self, page_num, delay_min=1500, delay_max=3500):
        # Создать конфигурацию контекста браузера для страницы
        context_name = f"context_page_{page_num}"
        delay = self.get_random_delay(delay_min, delay_max)
        
        return {
            "context_name": context_name,
            "user_agent": self.user_agent,
            "delay": delay,
            "context_kwargs": {
                "user_agent": self.user_agent,
                "locale": "ru-RU",
                "timezone_id": "Europe/Moscow",
                "extra_http_headers": {
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
                    "Accept-Encoding": "gzip, deflate, br",
                    "Connection": "keep-alive",
                    "Upgrade-Insecure-Requests": "1",
                    "Sec-Fetch-Dest": "document",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Site": "none",
                    "Cache-Control": "max-age=0",
                },
            }
        }
    
    def start_requests(self):
        # Генерация начальных запросов с использованием Playwright
        # Формируем URL поиска с правильной кодировкой
        encoded_category = quote(self.category, safe='')
        search_url = f"{self.base_search_url}?search={encoded_category}"
        
        self.logger.info(f"Начинаем поиск с URL: {search_url}")
        self.logger.info(f"Категория поиска: {self.category}")
        
        # Создаем контекст для первой страницы
        ctx = self.create_browser_context(self.page_num)
        
        yield scrapy.Request(
            url=search_url,
            callback=self.parse_search_results,
            errback=self.errback_page,
            meta={
                "playwright": True,
                "playwright_include_page": True,
                "playwright_context": ctx["context_name"],
                "playwright_context_kwargs": ctx["context_kwargs"],
                "playwright_page_methods": [
                    PageMethod("wait_for_timeout", ctx["delay"]),
                    PageMethod("evaluate", "window.scrollTo(0, 100)"),
                    PageMethod("wait_for_timeout", random.randint(800, 1500)),
                    PageMethod("evaluate", "window.scrollTo(0, 500)"),
                    PageMethod("wait_for_timeout", random.randint(1000, 2000)),
                    PageMethod("evaluate", "window.scrollTo(0, document.body.scrollHeight * 0.3)"),
                    PageMethod("wait_for_timeout", random.randint(500, 1000)),
                ],
                "playwright_page_goto_kwargs": {
                    "wait_until": "domcontentloaded",
                    "timeout": 40000,
                },
            },
        )
    
    def parse_search_results(self, response):
        # Парсинг результатов поиска
        try:
            # Ищем карточки товаров
            product_cards = response.css('article.product-card[data-nm-id]')
            
            if not product_cards:
                product_cards = response.css('article[data-nm-id]')
            
            self.logger.info(f"На странице {self.page_num} найдено {len(product_cards)} товаров")
            
            if not product_cards:
                self.logger.warning("Товары не найдены. Возможно, изменилась структура сайта или требуется капча.")
                # Если собрано меньше нужного, пробуем следующую страницу
                if self.collected_count < self.max_items and self.page_num < 50:
                    self.page_num += 1
                    encoded_category = quote(self.category, safe='')
                    next_page_url = f"{self.base_search_url}?search={encoded_category}&page={self.page_num}"
                    self.logger.info(f" Товары не найдены, переходим на страницу {self.page_num}")
                    # Создаем контекст для следующей страницы
                    ctx = self.create_browser_context(self.page_num, 2000, 3500)
                    
                    yield scrapy.Request(
                        url=next_page_url,
                        callback=self.parse_search_results,
                        errback=self.errback_page,
                        meta={
                            "playwright": True,
                            "playwright_include_page": True,
                            "playwright_context": ctx["context_name"],
                            "playwright_context_kwargs": ctx["context_kwargs"],
                            "playwright_page_methods": [
                                PageMethod("wait_for_timeout", ctx["delay"]),
                            ],
                            "playwright_page_goto_kwargs": {
                                "wait_until": "domcontentloaded",
                                "timeout": 40000,
                            },
                            "dont_cache": True,
                        },
                        priority=1,
                    )
                return
            
            # Обрабатываем каждый товар
            for idx, card in enumerate(product_cards, 1):
                if self.collected_count >= self.max_items:
                    break
                
                # Извлекаем ID товара
                product_id = card.css('::attr(data-nm-id)').get()
                if not product_id:
                    link = card.css('a.product-card__link::attr(href)').get()
                    if link:
                        match = re.search(r'/catalog/(\d+)/', link)
                        if match:
                            product_id = match.group(1)
                
                if not product_id:
                    continue
                
                # Формируем URL товара
                product_url = f"https://www.wildberries.ru/catalog/{product_id}/detail.aspx"
                
                # Извлекаем информацию из карточки
                name = card.css('span.product-card__name::text').get()
                if not name:
                    name = card.css('a.product-card__link::attr(aria-label)').get()
                if name:
                    name = name.strip()
                
                # Цена
                price = card.css('ins.price__lower-price::text, span.price__lower-price.red-price::text').get()
                if not price:
                    price = card.css('.price__lower-price::text').get()
                if price:
                    price = re.sub(r'[^\d]', '', str(price).replace('\xa0', '').replace(' ', ''))
                
                # Рейтинг
                rating = card.css('span.address-rate-mini::text').get()
                if rating:
                    rating = rating.strip()
                
                # Количество отзывов
                reviews_count = card.css('span.product-card__count::text').get()
                if reviews_count:
                    reviews_count = re.sub(r'[^\d]', '', str(reviews_count))
                
                # Бренд
                brand = card.css('span.product-card__brand::text').get()
                if brand:
                    brand = brand.strip()
                
                # Создаем item из карточки
                self.collected_count += 1
                current_item = self.collected_count
                
                # Используем название + бренд как описание
                description = f"{brand} {name}".strip() if brand else name or ""
                
                # Создаем словарь с данными товара
                item = {
                    'name': name or "Не указано",
                    'price': price or "0",
                    'url': product_url,
                    'store': "Wildberries",
                    'category': self.category,
                    'rating': rating or "0",
                    'reviews_count': reviews_count or "0",
                    'availability': "В наличии",
                    'description': description
                }
                
                self.logger.info(f" [{current_item}/{self.max_items}] Собрано: {name[:50] if name else 'Без названия'}... (Цена: {price})")
                
                yield item
            
            # Пагинация: переходим на следующую страницу
            # Если собрано меньше нужного количества, продолжаем
            if self.collected_count < self.max_items and self.page_num < 50:
                self.page_num += 1
                
                encoded_category = quote(self.category, safe='')
                next_page_url = f"{self.base_search_url}?search={encoded_category}&page={self.page_num}"
                
                # Создаем новый контекст для следующей страницы
                ctx = self.create_browser_context(self.page_num, 2000, 4000)
                
                # Добавляем Referer для более естественного поведения
                ctx["context_kwargs"]["extra_http_headers"]["Referer"] = f"{self.base_search_url}?search={encoded_category}&page={self.page_num - 1}"
                
                self.logger.info(f"Переходим на страницу {self.page_num}: {next_page_url} (Собрано: {self.collected_count}/{self.max_items})")
                self.logger.info(f"Используем новый контекст браузера: {ctx['context_name']} с User-Agent: {ctx['user_agent'][:50]}...")
                
                yield scrapy.Request(
                    url=next_page_url,
                    callback=self.parse_search_results,
                    errback=self.errback_page,
                    meta={
                        "playwright": True,
                        "playwright_include_page": True,
                        "playwright_context": ctx["context_name"],
                        "playwright_context_kwargs": ctx["context_kwargs"],
                        "playwright_page_methods": [
                            PageMethod("wait_for_timeout", ctx["delay"]),
                            PageMethod("evaluate", "window.scrollTo(0, 100)"),
                            PageMethod("wait_for_timeout", random.randint(1000, 2000)),
                            PageMethod("evaluate", "window.scrollTo(0, document.body.scrollHeight * 0.2)"),
                            PageMethod("wait_for_timeout", random.randint(800, 1500)),
                        ],
                        "playwright_page_goto_kwargs": {
                            "wait_until": "domcontentloaded",
                            "timeout": 40000,
                        },
                        "dont_cache": True,
                    },
                    priority=1,
                )
            elif self.collected_count >= self.max_items:
                self.logger.info(f"Собрано достаточно товаров: {self.collected_count}/{self.max_items}")
                
        except Exception as e:
            self.logger.error(f"Ошибка при парсинге результатов поиска: {e}")
    
    def errback_page(self, failure):
        # Обработка ошибок при загрузке страниц - сразу переходим на следующую страницу
        self.logger.error(f"Ошибка при загрузке страницы {self.page_num}: {failure.value}")
        self.logger.error(f"Собрано товаров: {self.collected_count}/{self.max_items}")
        
        # Сразу переходим на следующую страницу без повторных попыток
        if self.collected_count < self.max_items and self.page_num < 50:
            self.page_num += 1
            encoded_category = quote(self.category, safe='')
            next_page_url = f"{self.base_search_url}?search={encoded_category}&page={self.page_num}"
            
            # Создаем контекст для следующей страницы после ошибки
            ctx = self.create_browser_context(self.page_num, 2500, 4500)
            
            self.logger.info(f"Пропускаем проблемную страницу, переходим на страницу {self.page_num} (Собрано: {self.collected_count}/{self.max_items})")
            self.logger.info(f"Используем новый контекст браузера: {ctx['context_name']}")
            
            yield scrapy.Request(
                url=next_page_url,
                callback=self.parse_search_results,
                errback=self.errback_page,
                meta={
                    "playwright": True,
                    "playwright_include_page": True,
                    "playwright_context": ctx["context_name"],
                    "playwright_context_kwargs": ctx["context_kwargs"],
                    "playwright_page_methods": [
                        PageMethod("wait_for_timeout", ctx["delay"]),
                    ],
                    "playwright_page_goto_kwargs": {
                        "wait_until": "domcontentloaded",
                        "timeout": 40000,
                    },
                    "dont_cache": True,
                },
                priority=1,
            )
        else:
            self.logger.warning(f"Достигнут лимит страниц или товаров. Собрано: {self.collected_count}/{self.max_items}")
    
    def closed(self, reason):
        # Вызывается при закрытии паука
        self.logger.info("ПАУК ЗАВЕРШИЛ РАБОТУ")
        self.logger.info(f"Причина: {reason}")
        self.logger.info(f"ИТОГО СОБРАНО ТОВАРОВ: {self.collected_count}")
