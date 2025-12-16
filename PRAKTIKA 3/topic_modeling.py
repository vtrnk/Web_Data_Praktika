

import json
import re
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer
from sklearn.decomposition import NMF, LatentDirichletAllocation

# Русские стоп-слова
stopwords = {
    'и', 'это','также','в', 'во', 'не', 'что', 'он', 'на', 'я', 'с', 'со', 'как', 'а', 'то', 'все', 
    'она', 'так', 'его', 'но', 'да', 'ты', 'к', 'у', 'же', 'вы', 'за', 'бы', 'по', 
    'только', 'ее', 'мне', 'было', 'вот', 'от', 'меня', 'еще', 'нет', 'о', 'из', 
    'ему', 'теперь', 'когда', 'даже', 'ну', 'вдруг', 'ли', 'если', 'уже', 'или', 
    'ни', 'быть', 'был', 'него', 'до', 'вас', 'нибудь', 'опять', 'уж', 'вам', 'ведь', 
    'там', 'потом', 'себя', 'ничего', 'ей', 'может', 'они', 'тут', 'где', 'есть', 
    'надо', 'ней', 'для', 'мы', 'тебя', 'их', 'чем', 'была', 'сам', 'чтоб', 'без', 
    'будто', 'чего', 'раз', 'тоже', 'себе', 'под', 'будет', 'ж', 'тогда', 'кто', 
    'этот', 'того', 'потому', 'этого', 'какой', 'совсем', 'ним', 'здесь', 'этом', 
    'один', 'почти', 'мой', 'тем', 'чтобы', 'нее', 'сейчас', 'были', 'куда', 'зачем', 
    'всех', 'никогда', 'можно', 'при', 'наконец', 'два', 'об', 'другой', 'хоть', 
    'после', 'над', 'больше', 'тот', 'через', 'эти', 'нас', 'про', 'всего', 'них', 
    'какая', 'много', 'разве', 'три', 'эту', 'моя', 'впрочем', 'хорошо', 'свою', 
    'этой', 'перед', 'иногда', 'лучше', 'чуть', 'том', 'нельзя', 'такой', 'им', 
    'более', 'всегда', 'конечно', 'всю', 'между'
}


def preprocess_text(text, use_lemmatization=False):
    # Предобработка текста: удаление знаков препинания, токенизация
    if not text or not isinstance(text, str):
        return []
    
    # Приведение к нижнему регистру
    text = text.lower()
    
    # Удаление знаков препинания и цифр, оставляем только буквы и пробелы
    text = re.sub(r'[^а-яёa-z\s]', ' ', text)
    
    # Токенизация
    tokens = text.split()
    
    # Удаление стоп-слов и коротких слов
    tokens = [token for token in tokens if token not in stopwords and len(token) > 2]
    
   
    return tokens


def load_news_data(filepath):
    # Загрузка новостных данных
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    texts = []
    for item in data:
        # Объединяем title и text
        full_text = f"{item.get('title', '')} {item.get('text', '')}"
        texts.append(full_text)
    
    return texts


def load_products_data(filepath):
    # Загрузка данных о товарах
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    texts = []
    for item in data:
        # Объединяем name и description
        full_text = f"{item.get('name', '')} {item.get('description', '')}"
        texts.append(full_text)
    
    return texts


def create_vectors_tf_idf(texts, n_features=100, max_df=0.95, min_df=2):
    # Создание TF-IDF векторов
    # Преобразуем тексты в строки для векторизатора
    processed_texts = [' '.join(preprocess_text(text)) for text in texts]
    
    # Фильтруем пустые тексты
    processed_texts = [text for text in processed_texts if text.strip()]
    if not processed_texts:
        raise ValueError("Нет текстов после предобработки")
    
    # Используем только униграммы 
    ngram_range = (1, 1)
    
    vectorizer = TfidfVectorizer(
        max_features=n_features,
        max_df=max_df,
        min_df=min_df,
        ngram_range=ngram_range
    )
    
    tfidf = vectorizer.fit_transform(processed_texts)
    
    return vectorizer, tfidf


def create_vectors_count(texts, n_features=100, max_df=0.95, min_df=2):
    # Создание Count векторов
    # Преобразуем тексты в строки для векторизатора
    processed_texts = [' '.join(preprocess_text(text)) for text in texts]
    
    # Фильтруем пустые тексты
    processed_texts = [text for text in processed_texts if text.strip()]
    if not processed_texts:
        raise ValueError("Нет текстов после предобработки")
    
    # Используем только униграммы 
    ngram_range = (1, 1)
    
    vectorizer = CountVectorizer(
        max_features=n_features,
        max_df=max_df,
        min_df=min_df,
        ngram_range=ngram_range
    )
    
    count = vectorizer.fit_transform(processed_texts)
    
    return vectorizer, count


def plot_top_words(model, feature_names, n_top_words, title, save_path=None):
    # Визуализация топ-слов для каждой темы
    if not hasattr(model, 'components_'):
        return
    
    is_nmf = isinstance(model, NMF)
    n_components = len(model.components_)
    
    # Определение размеров сетки
    grid_configs = {
        6: (2, 3, (15, 8)),
        8: (2, 4, (20, 8)),
        10: (2, 5, (20, 8))
    }
    n_rows, n_cols, figsize = grid_configs.get(n_components, (2, 5, (20, 8)))
    
    fig, axes = plt.subplots(n_rows, n_cols, figsize=figsize, sharex=False)
    axes = axes.flatten()
    
    # Форматирование для NMF
    if is_nmf:
        formatter = FuncFormatter(lambda x, p: f'{x:.2f}')
    
    # Построение графиков для каждой темы
    for topic_idx, topic in enumerate(model.components_):
        top_indices = topic.argsort()[-n_top_words:][::-1]
        top_features = [feature_names[i] for i in top_indices]
        weights = topic[top_indices]
        
        ax = axes[topic_idx]
        ax.barh(range(len(weights)), weights)
        ax.set_yticks(range(len(weights)))
        ax.set_yticklabels(top_features, fontsize=8)
        ax.invert_yaxis()
        ax.set_title(f'Topic {topic_idx + 1}', fontsize=10)
        ax.set_xlabel('Weight', fontsize=8)
        
        if is_nmf:
            ax.xaxis.set_major_formatter(formatter)
    
    # Скрытие неиспользуемых осей
    for idx in range(n_components, len(axes)):
        axes[idx].set_visible(False)
    
    plt.suptitle(title, fontsize=14, y=1.02)
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
    else:
        plt.show()
    
    plt.close()


def evaluate_model_quality(model, texts_vectorized, vectorizer, model_type='lda'):
    # Оценка качества модели
    results = {}
    
    if model_type == 'lda':
        # Perplexity для LDA (чем меньше, тем лучше)
        try:
            perplexity = model.perplexity(texts_vectorized)
            results['perplexity'] = perplexity
        except:
            results['perplexity'] = None
    
    elif model_type == 'nmf':
        # Reconstruction error для NMF 
        try:
            W = model.transform(texts_vectorized)
            H = model.components_
            reconstructed = np.dot(W, H)
            original = texts_vectorized.toarray()
            reconstruction_error = np.mean((original - reconstructed) ** 2)
            results['reconstruction_error'] = reconstruction_error
        except:
            results['reconstruction_error'] = None
    
    return results




def analyze_dataset(texts, dataset_name, n_features=100, n_components=10, n_top_words=10):
    # Полный анализ датасета: LDA и NMF
    print(f"\n{dataset_name.upper()} ({n_components} топиков)")
    print(f"Загружено документов: {len(texts)}")
    
    
    # 1. TF-IDF векторизация для NMF

    if dataset_name == 'products':
        min_df_tfidf = 1
    else:  # news
        min_df_tfidf = 2
    
    print(f"Векторизация (tfidf) n_features={n_features}...")
    try:
        tfidf_vectorizer, tfidf = create_vectors_tf_idf(texts, n_features=n_features, min_df=min_df_tfidf)
        tfidf_feature_names = tfidf_vectorizer.get_feature_names_out()
    except Exception as e:
        return
    
    # 2. Count векторизация для LDA
    
    if dataset_name == 'products':
        n_features_lda = 120
        min_df_count = 1
    else:  # news
        n_features_lda = 175
        min_df_count = 2
    
    print(f"Векторизация (count) n_features={n_features_lda}...")
    try:
        count_vectorizer, count = create_vectors_count(texts, n_features=n_features_lda, min_df=min_df_count)
        count_feature_names = count_vectorizer.get_feature_names_out()
    except Exception as e:
        return
    
    # 3. NMF модель
    print("Обучение NMF...", end=' ')
    try:
        nmf = NMF(
            n_components=n_components,
            random_state=42,
            max_iter=1000,
            init='nndsvd',
            alpha_W=0.01,
            alpha_H=0.01,
            l1_ratio=0.0,
            solver='cd',
            tol=1e-4
        )
        
        nmf.fit(tfidf)
        print(f"Итераций: {nmf.n_iter_}")
    except Exception as e:
        nmf = None
    
    # 4. LDA модель
    print("Обучение LDA...", end=' ')
    try:
        # Фиксированные параметры в зависимости от датасета
        if dataset_name == 'products':
            # Товары: 120 документов - похожие описания ноутбуков
            max_iter_lda = 150
            doc_topic_prior = 0.5 / n_components
            topic_word_prior = 0.001
            learning_method_lda = 'batch'
            random_state_lda = 42
        else:  # news
            # Новости: 207 документов
            max_iter_lda = 100
            doc_topic_prior = 0.5 / n_components
            topic_word_prior = 0.001
            learning_method_lda = 'batch'
            random_state_lda = 42
        
        # Создаем параметры для LDA
        lda_params = {
            'n_components': n_components,
            'max_iter': max_iter_lda,
            'learning_method': learning_method_lda,
            'random_state': random_state_lda,
            'doc_topic_prior': doc_topic_prior,
            'topic_word_prior': topic_word_prior,
            'n_jobs': -1
        }
        
        lda = LatentDirichletAllocation(**lda_params)
        lda.fit(count)
        print(f"Итераций: {lda.n_iter_}")
    except Exception as e:
        return
    
    # 5. Визуализация
    print("Создание визуализаций...")
    
    # NMF
    if nmf is not None:
        plot_top_words(
            nmf, 
            tfidf_feature_names, 
            n_top_words,
            f'Topics in NMF model (Frobenius norm) - {dataset_name} ({n_components} topics)',
            f'{dataset_name}_nmf_{n_components}.png'
        )
    
    # LDA
    plot_top_words(
        lda,
        count_feature_names,
        n_top_words,
        f'Topics in LDA model - {dataset_name} ({n_components} topics)',
        f'{dataset_name}_lda_{n_components}.png'
    )
    
    # 6. Оценка качества - вывод в терминал
    print("\nМетрики качества:")
    if nmf is not None:
        nmf_quality = evaluate_model_quality(nmf, tfidf, tfidf_vectorizer, model_type='nmf')
        if nmf_quality.get('reconstruction_error') is not None:
            print(f"  NMF Reconstruction error: {nmf_quality['reconstruction_error']:.4f}")
    
    lda_quality = evaluate_model_quality(lda, count, count_vectorizer, model_type='lda')
    if lda_quality.get('perplexity') is not None:
        print(f"  LDA Perplexity: {lda_quality['perplexity']:.4f}")
        
    

def main():
    # Главная функция
    
    n_features = 200  
    n_top_words = 10  # Количество топ-слов
    n_components_list = [6, 8, 10]  # Разные количества тем для сравнения
    
    # Загружаем данные 
    try:
        news_texts = load_news_data('pstu_news.json')
        print(f"Загружено новостей: {len(news_texts)} документов")
    except FileNotFoundError:
        print("Файл pstu_news.json не найден. Проверьте наличие файла в директории проекта.")
        news_texts = None
    except Exception as e:
        news_texts = None
    
    try:
        products_texts = load_products_data('wildberries_products3.json')
        print(f"Загружено товаров: {len(products_texts)} документов")
    except FileNotFoundError:
        print("Файл wildberries_products3.json не найден. Проверьте наличие файла в директории проекта.")
        products_texts = None
    except Exception as e:
        products_texts = None
    
    # Анализ новостей с разным количеством топиков
    if news_texts:
        print("\nАНАЛИЗ НОВОСТЕЙ")
        for n_components in n_components_list:
            try:
                analyze_dataset(news_texts, 'news', n_features, n_components, n_top_words)
            except Exception as e:
                pass
    
    # Анализ товаров с разным количеством топиков
    if products_texts:
        print("\nАНАЛИЗ ТОВАРОВ")
        for n_components in n_components_list:
            try:
                analyze_dataset(products_texts, 'products', n_features, n_components, n_top_words)
            except Exception as e:
                pass
    
   


if __name__ == '__main__':
    main()
