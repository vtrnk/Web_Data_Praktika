# Модуль для сбора видео с различных источников и извлечения метаданных
import os
import json
from pathlib import Path
from typing import Dict, Optional, List
import yt_dlp
from datetime import datetime


class VideoCollector:
    # Класс для сбора видео и извлечения метаданных
    
    def __init__(self, output_dir: str = "videos"):
        # Инициализация сборщика видео
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.metadata_dir = self.output_dir / "metadata"
        self.metadata_dir.mkdir(exist_ok=True)
    
    def download_from_url(self, url: str, video_id: Optional[str] = None) -> Dict:
        # Скачивание видео по URL (YouTube, RuTube и др.)
        ydl_opts = {
            'format': 'best[height<=720]',  # Ограничение качества для экономии места
            'outtmpl': str(self.output_dir / '%(id)s.%(ext)s'),
            'writesubtitles': False,
            'writeautomaticsub': False,
            'quiet': True,
            'no_warnings': True,
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Получаем информацию о видео
                info = ydl.extract_info(url, download=True)
                
                video_id = video_id or info.get('id', 'unknown')
                filename = ydl.prepare_filename(info)
                
                # Извлекаем метаданные
                metadata = {
                    'id': video_id,
                    'title': info.get('title', 'Unknown'),
                    'description': info.get('description', ''),
                    'duration': info.get('duration', 0),
                    'uploader': info.get('uploader', 'Unknown'),
                    'upload_date': info.get('upload_date', ''),
                    'view_count': info.get('view_count', 0),
                    'like_count': info.get('like_count', 0),
                    'tags': info.get('tags', []),
                    'categories': info.get('categories', []),
                    # url убран из метаданных
                    'filename': filename,
                    'ext': info.get('ext', 'unknown'),
                    'resolution': f"{info.get('width', 0)}x{info.get('height', 0)}",
                    'fps': info.get('fps', 0),
                    'collected_at': datetime.now().isoformat(),
                }
                
                # Сохраняем метаданные
                metadata_path = self.metadata_dir / f"{video_id}_metadata.json"
                with open(metadata_path, 'w', encoding='utf-8') as f:
                    json.dump(metadata, f, ensure_ascii=False, indent=2)
                
                return metadata
                
        except Exception as e:
            print(f"Ошибка при скачивании видео {url}: {e}")
            return {}
    
    def add_local_video(self, file_path: str, video_id: Optional[str] = None) -> Dict:
        # Добавление локального видеофайла в систему
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"Файл не найден: {file_path}")
        
        video_id = video_id or file_path.stem
        
        # Преобразуем пути в абсолютные для сравнения
        file_path = file_path.resolve()
        dest_path = self.output_dir.resolve() / f"{video_id}{file_path.suffix}"
        
        # Если файл уже находится в нужной директории с нужным именем, используем его напрямую
        if file_path == dest_path:
            print(f"Файл уже в рабочей директории: {file_path}")
        elif file_path.parent == self.output_dir.resolve() and file_path.name == dest_path.name:
            # Файл уже в нужной папке, просто переименуем если нужно
            if file_path.name != dest_path.name:
                try:
                    file_path.rename(dest_path)
                except:
                    # Если не удалось переименовать, используем как есть
                    dest_path = file_path
        else:
            # Копируем файл в рабочую директорию только если он в другом месте
            import shutil
            import time
            
            # Пробуем скопировать файл с повторными попытками
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    # Если файл назначения уже существует и идентичен, пропускаем копирование
                    if dest_path.exists():
                        # Проверяем размеры файлов
                        if file_path.stat().st_size == dest_path.stat().st_size:
                            print(f"Файл уже существует в рабочей директории: {dest_path}")
                            break
                    
                    shutil.copy2(file_path, dest_path)
                    break
                except PermissionError as e:
                    if attempt < max_retries - 1:
                        print(f"Файл занят, попытка {attempt + 1}/{max_retries}...")
                        time.sleep(1)
                    else:
                        raise PermissionError(
                            f"Не удалось скопировать файл: {file_path}\n"
                            f"Файл занят другим процессом. Закройте все программы, использующие этот файл:\n"
                            f"- Видеоплееры\n"
                            f"- Редакторы кода (если файл открыт)\n"
                            f"- Другие приложения"
                        ) from e
                except Exception as e:
                    if "WinError 32" in str(e) or "Процесс не может получить доступ" in str(e):
                        raise PermissionError(
                            f"Файл занят другим процессом: {file_path}\n"
                            f"Закройте все программы, использующие этот файл, и попробуйте снова."
                        ) from e
                    raise
        
        # Извлекаем базовые метаданные
        metadata = {
            'id': video_id,
            'title': file_path.stem,
            'description': '',
            'filename': str(dest_path),
            'ext': file_path.suffix[1:],
            'collected_at': datetime.now().isoformat(),
            'source': 'local',
        }
        
        # Пытаемся получить дополнительную информацию через yt-dlp
        try:
            ydl_opts = {'quiet': True, 'no_warnings': True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(str(dest_path), download=False)
                if info:
                    metadata.update({
                        'duration': info.get('duration', 0),
                        'resolution': f"{info.get('width', 0)}x{info.get('height', 0)}",
                        'fps': info.get('fps', 0),
                    })
        except:
            pass
        
        # Сохраняем метаданные
        metadata_path = self.metadata_dir / f"{video_id}_metadata.json"
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        
        return metadata
    
    def get_metadata(self, video_id: str) -> Optional[Dict]:
        # Получение метаданных видео
        metadata_path = self.metadata_dir / f"{video_id}_metadata.json"
        if metadata_path.exists():
            with open(metadata_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None
    
    def list_videos(self) -> List[Dict]:
        # Получение списка всех собранных видео
        videos = []
        for metadata_file in self.metadata_dir.glob("*_metadata.json"):
            with open(metadata_file, 'r', encoding='utf-8') as f:
                videos.append(json.load(f))
        return videos

