# Модуль для обработки и интерпретации аудиодорожки
import whisper
from pathlib import Path
from typing import Dict, List, Optional
import json
from datetime import timedelta


class AudioAnalyzer:
    # Класс для анализа аудиодорожки видео
    
    def __init__(self):
        # Инициализация анализатора аудио
        print("Загрузка модели Whisper base...")
        self.model = whisper.load_model("base")
        self.model_size = "base"
    
    def extract_audio(self, video_path: str, audio_path: Optional[str] = None) -> str:
        # Возвращает путь к видео (Whisper работает напрямую с видеофайлом)
        video_path = Path(video_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Видео не найдено: {video_path}")
        
        return str(video_path.resolve())
    
    def transcribe(self, audio_path: str, language: Optional[str] = None) -> Dict:
        # Транскрипция аудио в текст
        audio_path = Path(audio_path).resolve()
        
        if not audio_path.exists():
            raise FileNotFoundError(f"Файл не найден: {audio_path}")
        
        is_video = audio_path.suffix.lower() in ['.mp4', '.avi', '.mov', '.mkv', '.webm', '.flv', '.m4v']
        file_type = "видео" if is_video else "аудио"
        
        audio_path_str = str(audio_path)
        print(f"Транскрибирование {file_type}: {audio_path_str}")
        if is_video:
            print("Это может занять некоторое время...")
        
        # Транскрибирование (Whisper может работать как с аудио, так и с видео)
        result = self.model.transcribe(
            audio_path_str,
            language=language,
            verbose=False,
            fp16=False
        )
        
        # Форматируем результат
        transcription = {
            'text': result['text'],
            'language': result.get('language', 'unknown'),
            'segments': []
        }
        
        for segment in result.get('segments', []):
            transcription['segments'].append({
                'id': segment.get('id', 0),
                'start': segment.get('start', 0.0),
                'end': segment.get('end', 0.0),
                'text': segment.get('text', ''),
                'no_speech_prob': segment.get('no_speech_prob', 0.0),
                'avg_logprob': segment.get('avg_logprob', 0.0),
            })
        
        return transcription
    
    def analyze_video_audio(self, video_path: str, video_id: str, 
                           language: Optional[str] = None) -> Dict:
        # Полный анализ аудио видео (извлечение + транскрипция)
        # Извлекаем аудио 
        audio_path = self.extract_audio(video_path)
        
        # Транскрибируем 
        print(f"Начало транскрибирования... Это может занять некоторое время.")
        transcription = self.transcribe(audio_path, language)
        print(f"Транскрибирование завершено.")
        
        # Анализируем сегменты
        significant_segments = [
            seg for seg in transcription['segments']
            if seg['no_speech_prob'] < 0.5 and seg['avg_logprob'] > -0.5
        ]
        
        results = {
            'video_id': video_id,
            'audio_path': audio_path,
            'transcription': transcription,
            'total_segments': len(transcription['segments']),
            'significant_segments': len(significant_segments),
            'full_text': transcription['text'],
            'language': transcription['language'],
        }
        
        # Сохраняем результаты
        results_path = Path("analysis_results") / f"{video_id}_audio_analysis.json"
        results_path.parent.mkdir(exist_ok=True)
        with open(results_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        return results
    
    def get_temporal_text_events(self, transcription: Dict, 
                                 min_length: int = 15,
                                 min_confidence: float = 0.4,
                                 min_duration: float = 1.5,
                                 min_interval: float = 5.0) -> List[Dict]:
        # Выявление значимых текстовых событий по времени
        events = []
        last_event_time = -min_interval  # Для фильтрации по интервалу
        
        for segment in transcription.get('segments', []):
            text = segment['text'].strip()
            no_speech_prob = segment.get('no_speech_prob', 0.5)
            confidence = 1.0 - no_speech_prob
            duration = segment.get('end', 0) - segment.get('start', 0)
            timestamp = segment.get('start', 0)
            
            # Фильтруем по длине текста, уверенности, длительности и интервалу
            if (len(text) >= min_length and 
                confidence >= min_confidence and 
                duration >= min_duration and
                timestamp - last_event_time >= min_interval):
                
                events.append({
                    'timestamp': timestamp,
                    'end_time': segment.get('end', 0),
                    'duration': duration,
                    'text': text,
                    'confidence': confidence,
                })
                last_event_time = timestamp
        
        return sorted(events, key=lambda x: x['timestamp'])

