# Основная система анализа видео
# Объединяет все модули в единую систему
import json
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime

from video_collector import VideoCollector
from video_decomposer import VideoDecomposer
from visual_analyzer import VisualAnalyzer
from audio_analyzer import AudioAnalyzer
from topic_analyzer import TopicAnalyzer


class VideoAnalysisSystem:
    # Основной класс системы анализа видео
    
    def __init__(self, 
                 videos_dir: str = "videos",
                 frames_dir: str = "frames"):
        # Инициализация системы
        self.collector = VideoCollector(videos_dir)
        self.decomposer = VideoDecomposer(frames_dir)
        self.visual_analyzer = VisualAnalyzer()
        self.audio_analyzer = AudioAnalyzer()
        self.topic_analyzer = TopicAnalyzer()
        
        self.results_dir = Path("analysis_results")
        self.results_dir.mkdir(exist_ok=True)
    
    def process_video(self, 
                     video_source: str,
                     video_id: Optional[str] = None,
                     is_url: bool = False,
                     frame_interval: float = 1.0,
                     analyze_audio: bool = True,
                     analyze_visual: bool = True,
                     min_confidence: float = 0.25) -> Dict:
        # Полная обработка одного видео
        print(f"Обработка видео: {video_source}")
        
        # 1. Сбор видео
        try:
            if is_url:
                metadata = self.collector.download_from_url(video_source, video_id)
            else:
                metadata = self.collector.add_local_video(video_source, video_id)
        except PermissionError as e:
            raise PermissionError(
                f"Не удалось обработать видео: {video_source}\n"
                f"Причина: {str(e)}\n"
                f"Решение: Закройте все программы, использующие этот файл (видеоплееры, редакторы и т.д.)"
            ) from e
        
        if not metadata:
            raise ValueError(f"Не удалось получить видео: {video_source}")
        
        video_id = metadata['id']
        video_path = metadata['filename']
        
        print(f"Видео ID: {video_id}")
        print(f"Путь: {video_path}")
        
        results = {
            'video_id': video_id,
            'metadata': metadata,
            'processed_at': datetime.now().isoformat(),
        }
        
        # 2. Декомпозиция
        print("Декомпозиция видео...")
        frames_info = self.decomposer.extract_frames(
            video_path, video_id, frame_interval
        )
        
        results['decomposition'] = {
            'frames_count': len(frames_info),
            'frames_info': frames_info[:10],  # Первые 10 для примера
        }
        
        # 3. Визуальный анализ
        if analyze_visual:
            print("Визуальный анализ...")
            visual_results = self.visual_analyzer.analyze_video_frames(
                frames_info, video_id, min_confidence
            )
            results['visual_analysis'] = visual_results
            
            # Временные паттерны
            temporal_patterns = self.visual_analyzer.get_temporal_patterns(
                visual_results['frame_analyses']
            )
            results['temporal_patterns'] = temporal_patterns
        
        # 4. Аудио анализ
        if analyze_audio:
            print("Анализ аудио...")
            try:
                # Преобразуем путь в абсолютный
                video_path_abs = Path(video_path).resolve()
                if not video_path_abs.exists():
                    raise FileNotFoundError(f"Видео не найдено: {video_path_abs}")
                
                audio_results = self.audio_analyzer.analyze_video_audio(
                    str(video_path_abs), video_id
                )
                results['audio_analysis'] = audio_results
                
                # Текстовые события
                text_events = self.audio_analyzer.get_temporal_text_events(
                    audio_results['transcription']
                )
                results['text_events'] = text_events
            except Exception as e:
                print(f"Ошибка при анализе аудио: {e}")
                print("Продолжаем без аудио анализа...")
                results['audio_analysis'] = None
                results['text_events'] = []
        
        # 5. Сохранение результатов
        results_path = self.results_dir / f"{video_id}_full_analysis.json"
        with open(results_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        print(f"Анализ завершен. Результаты сохранены: {results_path}")
        
        return results
    
    def process_multiple_videos(self, video_sources: List[Dict]) -> List[Dict]:
        # Обработка нескольких видео
        all_results = []
        
        for video_config in video_sources:
            try:
                result = self.process_video(
                    video_source=video_config['source'],
                    video_id=video_config.get('video_id'),
                    is_url=video_config.get('is_url', False),
                )
                all_results.append(result)
            except Exception as e:
                print(f"Ошибка при обработке {video_config['source']}: {e}")
                continue
        
        return all_results
    
    def analyze_topics(self, video_ids: Optional[List[str]] = None) -> Dict:
        # Тематический анализ всех обработанных видео
        # Загружаем все результаты
        video_data = []
        
        if video_ids is None:
            # Загружаем все
            for result_file in self.results_dir.glob("*_full_analysis.json"):
                with open(result_file, 'r', encoding='utf-8') as f:
                    video_data.append(json.load(f))
        else:
            # Загружаем указанные
            for video_id in video_ids:
                result_file = self.results_dir / f"{video_id}_full_analysis.json"
                if result_file.exists():
                    with open(result_file, 'r', encoding='utf-8') as f:
                        video_data.append(json.load(f))
        
        if not video_data:
            return {'error': 'Нет данных для анализа'}
        
        # Тематический анализ
        topic_distribution = self.topic_analyzer.get_topic_distribution(video_data)
        
        # Сохраняем
        topic_results_path = self.results_dir / "topic_analysis.json"
        with open(topic_results_path, 'w', encoding='utf-8') as f:
            json.dump(topic_distribution, f, ensure_ascii=False, indent=2)
        
        return topic_distribution
    
    def get_video_summary(self, video_id: str) -> Dict:
        # Получение сводки по видео
        result_file = self.results_dir / f"{video_id}_full_analysis.json"
        if not result_file.exists():
            return {'error': f'Анализ для видео {video_id} не найден'}
        
        with open(result_file, 'r', encoding='utf-8') as f:
            full_analysis = json.load(f)
        
        summary = {
            'video_id': video_id,
            'title': full_analysis.get('metadata', {}).get('title', 'Unknown'),
            'duration': full_analysis.get('metadata', {}).get('duration', 0),
        }
        
        # Визуальные характеристики
        if 'visual_analysis' in full_analysis and full_analysis['visual_analysis']:
            visual = full_analysis['visual_analysis']
            summary['visual'] = {
                'total_detections': visual.get('total_detections', 0),
                'object_statistics': visual.get('object_statistics', {}),
                'significant_events_count': len(visual.get('significant_events', [])),
            }
        
        # Аудио характеристики
        if 'audio_analysis' in full_analysis and full_analysis['audio_analysis']:
            audio = full_analysis['audio_analysis']
            summary['audio'] = {
                'language': audio.get('language', 'unknown'),
                'text_length': len(audio.get('full_text', '')),
            }
        
        return summary
    
    def list_analyzed_videos(self) -> List[Dict]:
        # Список всех проанализированных видео
        summaries = []
        
        for result_file in self.results_dir.glob("*_full_analysis.json"):
            video_id = result_file.stem.replace('_full_analysis', '')
            summary = self.get_video_summary(video_id)
            if 'error' not in summary:
                summaries.append(summary)
        
        return summaries

