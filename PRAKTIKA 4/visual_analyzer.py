# Модуль для анализа визуальных характеристик и содержания видео
from ultralytics import YOLO
import cv2
import numpy as np
from pathlib import Path
from typing import List, Dict, Tuple
import json
from collections import Counter
import pandas as pd


class VisualAnalyzer:
    # Класс для анализа визуального содержимого видео
    
    def __init__(self):
        # Инициализация анализатора
        self.model = YOLO("yolov8n.pt")
        self.model_name = "yolov8n.pt"
    
    def analyze_frame(self, frame_path: str) -> Dict:
        # Анализ одного кадра
        results = self.model(frame_path)
        
        detections = []
        for result in results:
            boxes = result.boxes
            for box in boxes:
                cls = int(box.cls[0])
                conf = float(box.conf[0])
                name = self.model.names[cls]
                
                # Координаты bounding box
                xyxy = box.xyxy[0].cpu().numpy()
                
                detections.append({
                    'class': name,
                    'class_id': cls,
                    'confidence': conf,
                    'bbox': {
                        'x1': float(xyxy[0]),
                        'y1': float(xyxy[1]),
                        'x2': float(xyxy[2]),
                        'y2': float(xyxy[3]),
                    }
                })
        
        return {
            'frame_path': frame_path,
            'detections': detections,
            'detection_count': len(detections),
        }
    
    def analyze_video_frames(self, frames_info: List[Dict], 
                            video_id: str, min_confidence: float = 0.25) -> Dict:
        # Анализ всех кадров видео
        all_detections = []
        frame_analyses = []
        
        for frame_info in frames_info:
            frame_path = frame_info['path']
            timestamp = frame_info['timestamp']
            
            analysis = self.analyze_frame(frame_path)
            
            # Фильтруем по уверенности
            filtered_detections = [
                d for d in analysis['detections'] 
                if d['confidence'] >= min_confidence
            ]
            
            frame_analysis = {
                'timestamp': timestamp,
                'frame_number': frame_info['frame_number'],
                'detections': filtered_detections,
                'detection_count': len(filtered_detections),
            }
            
            frame_analyses.append(frame_analysis)
            all_detections.extend(filtered_detections)
        
        # Статистика по объектам
        object_counts = Counter([d['class'] for d in all_detections])
        object_stats = {
            obj: {
                'count': count,
                'percentage': (count / len(all_detections) * 100) if all_detections else 0
            }
            for obj, count in object_counts.items()
        }
        
        # Временные метки значимых событий (кадры с наибольшим количеством объектов)
        significant_events = sorted(
            frame_analyses,
            key=lambda x: x['detection_count'],
            reverse=True
        )[:10]  # Топ-10 кадров с наибольшим количеством объектов
        
        results = {
            'video_id': video_id,
            'total_frames_analyzed': len(frame_analyses),
            'total_detections': len(all_detections),
            'object_statistics': object_stats,
            'significant_events': [
                {
                    'timestamp': event['timestamp'],
                    'frame_number': event['frame_number'],
                    'detection_count': event['detection_count'],
                    'objects': [d['class'] for d in event['detections']],
                }
                for event in significant_events
            ],
            'frame_analyses': frame_analyses,
        }
        
        # Сохраняем результаты
        results_path = Path("analysis_results") / f"{video_id}_visual_analysis.json"
        results_path.parent.mkdir(exist_ok=True)
        with open(results_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        return results
    
    def get_temporal_patterns(self, frame_analyses: List[Dict], 
                             window_size: float = 5.0) -> List[Dict]:
        # Выявление временных паттернов появления объектов
        if not frame_analyses:
            return []
        
        # Группируем по временным окнам
        patterns = []
        current_window_start = 0.0
        window_detections = []
        
        for analysis in sorted(frame_analyses, key=lambda x: x['timestamp']):
            timestamp = analysis['timestamp']
            
            if timestamp >= current_window_start + window_size:
                # Сохраняем паттерн текущего окна
                if window_detections:
                    window_objects = Counter([
                        d['class'] for det in window_detections 
                        for d in det['detections']
                    ])
                    patterns.append({
                        'start_time': current_window_start,
                        'end_time': current_window_start + window_size,
                        'dominant_objects': dict(window_objects.most_common(5)),
                        'detection_count': sum(len(d['detections']) for d in window_detections),
                    })
                
                # Начинаем новое окно
                current_window_start = timestamp
                window_detections = []
            
            window_detections.append(analysis)
        
        # Сохраняем последнее окно
        if window_detections:
            window_objects = Counter([
                d['class'] for det in window_detections 
                for d in det['detections']
            ])
            patterns.append({
                'start_time': current_window_start,
                'end_time': current_window_start + window_size,
                'dominant_objects': dict(window_objects.most_common(5)),
                'detection_count': sum(len(d['detections']) for d in window_detections),
            })
        
        return patterns

