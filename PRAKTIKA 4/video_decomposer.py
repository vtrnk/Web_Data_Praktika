# Модуль для декомпозиции видео на кадры
import cv2
import numpy as np
from pathlib import Path
from typing import List, Dict, Tuple
import json
from datetime import timedelta


class VideoDecomposer:
    # Класс для декомпозиции видео на кадры
    
    def __init__(self, frames_dir: str = "frames"):
        # Инициализация декомпозитора
        self.frames_dir = Path(frames_dir)
        self.frames_dir.mkdir(exist_ok=True)
    
    def extract_frames(self, video_path: str, video_id: str, 
                      frame_interval: float = 1.0) -> List[Dict]:
        # Извлечение кадров из видео с заданным интервалом
        video_path = Path(video_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Видео не найдено: {video_path}")
        
        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0
        
        frame_interval_frames = int(fps * frame_interval)
        
        frames_info = []
        frame_dir = self.frames_dir / video_id
        frame_dir.mkdir(exist_ok=True)
        
        frame_count = 0
        saved_count = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            if frame_count % frame_interval_frames == 0:
                timestamp = frame_count / fps if fps > 0 else 0
                frame_filename = frame_dir / f"frame_{saved_count:06d}_{timestamp:.2f}s.jpg"
                
                cv2.imwrite(str(frame_filename), frame)
                
                frames_info.append({
                    'frame_number': frame_count,
                    'saved_index': saved_count,
                    'timestamp': timestamp,
                    'path': str(frame_filename),
                })
                saved_count += 1
            
            frame_count += 1
        
        cap.release()
        
        # Сохраняем информацию о кадрах
        frames_info_path = frame_dir / "frames_info.json"
        with open(frames_info_path, 'w', encoding='utf-8') as f:
            json.dump({
                'video_id': video_id,
                'total_frames': total_frames,
                'extracted_frames': len(frames_info),
                'fps': fps,
                'duration': duration,
                'frame_interval': frame_interval,
                'frames': frames_info
            }, f, ensure_ascii=False, indent=2)
        
        return frames_info
    
    def get_video_info(self, video_path: str) -> Dict:
        # Получение базовой информации о видео
        video_path = Path(video_path)
        if not video_path.exists():
            raise FileNotFoundError(f"Видео не найдено: {video_path}")
        
        cap = cv2.VideoCapture(str(video_path))
        
        info = {
            'width': int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            'height': int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
            'fps': cap.get(cv2.CAP_PROP_FPS),
            'total_frames': int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            'fourcc': int(cap.get(cv2.CAP_PROP_FOURCC)),
        }
        
        info['duration'] = info['total_frames'] / info['fps'] if info['fps'] > 0 else 0
        
        cap.release()
        return info

