# Модуль для тематического анализа и группировки видео
import json
from pathlib import Path
from typing import List, Dict
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity
import pandas as pd
from collections import Counter


class TopicAnalyzer:
    # Класс для тематического анализа и группировки видео
    
    def __init__(self):
        # Инициализация анализатора тем
        # стоп-слова 
        russian_stop_words = [
            'и', 'в', 'во', 'не', 'что', 'он', 'на', 'я', 'с', 'со', 'как', 'а', 'то', 'все', 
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
            'более', 'всегда', 'конечно', 'всю', 'между', 'это', 'этих', 'всё', 'эта', 
            'этот', 'это', 'эти', 'эту', 'этой', 'этом', 'этого', 'этому', 'этим', 'этими'
        ]
        
        self.vectorizer = TfidfVectorizer(
            max_features=100,
            stop_words=russian_stop_words,
            ngram_range=(1, 2),
            min_df=2,
            max_df=0.95
        )
    
    def extract_text_features(self, video_data: List[Dict]) -> tuple:
        # Извлечение текстовых признаков из видео
        texts = []
        video_ids = []
        
        for video in video_data:
            # Объединяем текст из разных источников
            text_parts = []
            
            # Транскрипция
            if 'audio_analysis' in video and video['audio_analysis']:
                text_parts.append(video['audio_analysis'].get('full_text', ''))
            
            # Метаданные
            if 'metadata' in video and video['metadata']:
                metadata = video['metadata']
                text_parts.append(metadata.get('title', ''))
                # description убран из анализа
                text_parts.extend(metadata.get('tags', []))
            
            full_text = ' '.join(text_parts)
            if full_text.strip():
                texts.append(full_text)
                video_ids.append(video.get('video_id', 'unknown'))
        
        if not texts:
            return [], np.array([])
        
        # Векторизация
        features = self.vectorizer.fit_transform(texts)
        
        return video_ids, features
    
    def cluster_videos(self, video_data: List[Dict], n_clusters: int = 5) -> Dict:
        # Кластеризация видео по темам
        video_ids, features = self.extract_text_features(video_data)
        
        if len(video_ids) == 0:
            return {
                'clusters': {},
                'cluster_centers': [],
                'n_clusters': 0,
            }
        
        if len(video_ids) < n_clusters:
            n_clusters = len(video_ids)
        
        # Кластеризация
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        cluster_labels = kmeans.fit_predict(features)
        
        # Группировка по кластерам
        clusters = {}
        for video_id, label in zip(video_ids, cluster_labels):
            # Преобразуем numpy int в Python int
            label = int(label)
            if label not in clusters:
                clusters[label] = []
            clusters[label].append(video_id)
        
        # Ключевые слова для каждого кластера
        feature_names = self.vectorizer.get_feature_names_out()
        cluster_keywords = {}
        
        for cluster_id in range(n_clusters):
            cluster_indices = np.where(cluster_labels == cluster_id)[0]
            if len(cluster_indices) > 0:
                cluster_features = features[cluster_indices].mean(axis=0).A1
                top_indices = cluster_features.argsort()[-10:][::-1]
                keywords = [str(feature_names[i]) for i in top_indices]
                cluster_keywords[int(cluster_id)] = keywords
        
        # Преобразуем все numpy типы в Python типы
        video_clusters = {}
        for video_id, label in zip(video_ids, cluster_labels):
            video_clusters[video_id] = int(label)
        
        return {
            'clusters': {int(k): v for k, v in clusters.items()},
            'cluster_keywords': {int(k): v for k, v in cluster_keywords.items()},
            'cluster_centers': [[float(x) for x in row] for row in kmeans.cluster_centers_.tolist()],
            'n_clusters': int(n_clusters),
            'video_clusters': video_clusters,
        }
    
    def get_topic_distribution(self, video_data: List[Dict]) -> Dict:
        # Получение тематического распределения контента
        # Использует кластеризацию для группировки видео по темам
        # Определяем оптимальное количество кластеров
        n_videos = len(video_data)
        
        # Для кластеризации: минимум 2, максимум 5, но не больше количества видео
        # Если видео много, используем формулу: примерно половина от количества видео
        n_clusters = min(max(2, n_videos // 2), 5, n_videos)
        
        # Используем только кластеризацию
        clusters = self.cluster_videos(video_data, n_clusters=n_clusters)
        
        return {
            'clustering': clusters,
        }

