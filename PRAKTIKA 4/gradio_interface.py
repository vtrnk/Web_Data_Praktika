# Интерактивный интерфейс на Gradio для системы анализа видео
import gradio as gr
import json
from pathlib import Path
from typing import List, Dict, Optional
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import subprocess
import platform
import os

from video_analysis_system import VideoAnalysisSystem


class GradioInterface:
    # Класс для создания Gradio интерфейса
    
    def __init__(self, system: VideoAnalysisSystem):
        # Инициализация интерфейса
        self.system = system
    
    def process_video_interface(self, video_source: str, is_url: bool, 
                               video_id: Optional[str]):
        # Интерфейс для обработки видео
        try:
            result = self.system.process_video(
                video_source=video_source,
                video_id=video_id if video_id else None,
                is_url=is_url,
                frame_interval=1.0
            )
            
            summary = self.system.get_video_summary(result['video_id'])
            
            output = f"Видео успешно обработано!\n\n"
            output += f"ID: {summary['video_id']}\n"
            output += f"Название: {summary.get('title', 'Unknown')}\n"
            output += f"Длительность: {summary.get('duration', 0):.2f} сек\n\n"
            
            if 'visual' in summary:
                output += f"Визуальный анализ:\n"
                output += f"- Обнаружено объектов: {summary['visual']['total_detections']}\n"
                output += f"- Значимых событий: {summary['visual']['significant_events_count']}\n\n"
            
            if 'audio' in summary:
                output += f"Аудио анализ:\n"
                output += f"- Язык: {summary['audio']['language']}\n"
                output += f"- Длина текста: {summary['audio']['text_length']} символов\n"
            
            return output, result['video_id']
        except Exception as e:
            return f"Ошибка: {str(e)}", None
    
    def show_timeline(self, video_id: str):
        # Отображение временной шкалы
        if not video_id:
            return None, "Выберите видео"
        
        result_file = self.system.results_dir / f"{video_id}_full_analysis.json"
        if not result_file.exists():
            return None, "Анализ не найден"
        
        with open(result_file, 'r', encoding='utf-8') as f:
            analysis = json.load(f)
        
        # Собираем события
        events = []
        
        # Визуальные события
        if 'visual_analysis' in analysis:
            for event in analysis['visual_analysis'].get('significant_events', []):
                events.append({
                    'timestamp': event['timestamp'],
                    'type': 'visual',
                    'description': f"Объекты: {', '.join(event['objects'][:3])}",
                    'count': event['detection_count'],
                })
        
        # Текстовые события
        if 'text_events' in analysis:
            # Показываем все события, не только первые 10
            for event in analysis['text_events']:
                events.append({
                    'timestamp': event['timestamp'],
                    'type': 'audio',
                    'description': event['text'][:100] + '...' if len(event['text']) > 100 else event['text'],
                    'count': 1,
                })
        
        if not events:
            return None, "События не найдены"
        
        # Создаем DataFrame
        df = pd.DataFrame(events)
        df = df.sort_values('timestamp')
        
        # Создаем интерактивную временную шкалу
        fig = go.Figure()
        
        # Визуальные события
        visual_events = df[df['type'] == 'visual']
        if not visual_events.empty:
            fig.add_trace(go.Scatter(
                x=visual_events['timestamp'],
                y=[1] * len(visual_events),
                mode='markers',
                name='Визуальные события',
                marker=dict(size=visual_events['count'] * 2, color='blue'),
                text=visual_events['description'],
                hovertemplate='<b>Время:</b> %{x:.2f}с<br>%{text}<extra></extra>'
            ))
        
        # Аудио события
        audio_events = df[df['type'] == 'audio']
        if not audio_events.empty:
            fig.add_trace(go.Scatter(
                x=audio_events['timestamp'],
                y=[0.5] * len(audio_events),
                mode='markers',
                name='Аудио события',
                marker=dict(size=10, color='green'),
                text=audio_events['description'],
                hovertemplate='<b>Время:</b> %{x:.2f}с<br>%{text}<extra></extra>'
            ))
        
        fig.update_layout(
            title=f'Временная шкала событий: {video_id}',
            xaxis_title='Время (секунды)',
            yaxis=dict(showticklabels=False, range=[0, 1.5]),
            hovermode='closest',
            height=400
        )
        
        # Список только визуальных событий для навигации (интерактивный)
        visual_events_list = []
        for e in sorted(events, key=lambda x: x['timestamp']):
            if e['type'] == 'visual':  # Только визуальные события
                timestamp = e['timestamp']
                description = e['description'][:80] + '...' if len(e['description']) > 80 else e['description']
                visual_events_list.append({
                    'Время': f"{timestamp:.2f}с",
                    'Описание': description,
                    'timestamp': timestamp
                })
        
        df_events = pd.DataFrame(visual_events_list) if visual_events_list else pd.DataFrame(columns=['Время', 'Описание'])
        
        return fig, df_events
    
    def show_statistics(self, video_id: str):
        # Отображение статистики
        if not video_id:
            return None, None
        
        result_file = self.system.results_dir / f"{video_id}_full_analysis.json"
        if not result_file.exists():
            return None, "Анализ не найден"
        
        with open(result_file, 'r', encoding='utf-8') as f:
            analysis = json.load(f)
        
        stats_text = ""
        charts = []
        
        # Статистика по объектам
        if 'visual_analysis' in analysis:
            obj_stats = analysis['visual_analysis'].get('object_statistics', {})
            if obj_stats:
                df_objects = pd.DataFrame([
                    {'Объект': obj, 'Количество': stats['count'], 'Процент': stats['percentage']}
                    for obj, stats in obj_stats.items()
                ])
                
                fig_objects = px.bar(
                    df_objects.head(10),
                    x='Объект',
                    y='Количество',
                    title='Топ-10 обнаруженных объектов'
                )
                charts.append(fig_objects)
                
                stats_text += "Объекты:\n"
                for obj, stats in list(obj_stats.items())[:10]:
                    stats_text += f"- {obj}: {stats['count']} ({stats['percentage']:.1f}%)\n"
                stats_text += "\n"
        
        # Временные паттерны
        if 'temporal_patterns' in analysis:
            patterns = analysis['temporal_patterns']
            if patterns:
                df_patterns = pd.DataFrame([
                    {
                        'Время': f"{p['start_time']:.1f}-{p['end_time']:.1f}с",
                        'Детекций': p['detection_count']
                    }
                    for p in patterns
                ])
                
                fig_patterns = px.line(
                    df_patterns,
                    x='Время',
                    y='Детекций',
                    title='Временные паттерны детекций'
                )
                charts.append(fig_patterns)
        
        return charts[0] if charts else None, stats_text
    
    def show_topic_distribution(self):
        # Отображение тематического распределения
        try:
            topic_dist = self.system.analyze_topics()
            
            if 'error' in topic_dist:
                return "Нет данных для анализа тем"
            
            output = "Тематическое распределение:\n\n"
            
            # Кластеризация
            if 'clustering' in topic_dist:
                clusters = topic_dist['clustering']
                output += "Кластеры (группы похожих видео):\n"
                for cluster_id, videos in sorted(clusters['clusters'].items()):
                    keywords = clusters.get('cluster_keywords', {}).get(cluster_id, [])
                    output += f"\nКластер {cluster_id}:\n"
                    output += f"  Видео в кластере: {len(videos)}\n"
                    output += f"  ID видео: {', '.join(videos)}\n"
                    if keywords:
                        output += f"  Ключевые слова темы: {', '.join(keywords[:5])}\n"
            
            return output
        except Exception as e:
            return f"Ошибка: {str(e)}"
    
    def refresh_video_list(self):
        # Обновление списка видео (для одного dropdown)
        videos = self.system.list_analyzed_videos()
        video_ids = [v['video_id'] for v in videos]
        # В Gradio 4.0+ используем gr.update() для обновления choices и value
        return gr.update(choices=video_ids, value=video_ids[0] if video_ids else None)
    
    def refresh_both_video_lists(self):
        # Обновление списков видео для обоих dropdown
        videos = self.system.list_analyzed_videos()
        video_ids = [v['video_id'] for v in videos]
        updated = gr.update(choices=video_ids, value=video_ids[0] if video_ids else None)
        return updated, updated
    
    def create_interface(self):
        # Создание Gradio интерфейса
        # Получаем список видео
        analyzed_videos = self.system.list_analyzed_videos()
        video_ids = [v['video_id'] for v in analyzed_videos]
        
        with gr.Blocks(title="Практика 4") as interface:
            gr.Markdown("# ")
            gr.Markdown("Загрузите видео или укажите URL для анализа")
            
            with gr.Tabs():
                # Вкладка обработки
                with gr.Tab("Обработка видео"):
                    with gr.Row():
                        with gr.Column():
                            video_input = gr.Textbox(
                                label="URL или путь к видео",
                                placeholder="Ссылка Рутуб или путь video.mp4"
                            )
                            is_url_checkbox = gr.Checkbox(
                                label="Это URL",
                                value=True
                            )
                            video_id_input = gr.Textbox(
                                label="ID видео (опционально)"
                            )
                            process_btn = gr.Button("Обработать видео", variant="primary")
                        
                        with gr.Column():
                            process_output = gr.Textbox(
                                label="Результат обработки",
                                lines=10
                            )
                            processed_video_id = gr.Textbox(
                                label="ID обработанного видео",
                                visible=False
                            )
                    
                    process_btn.click(
                        fn=self.process_video_interface,
                        inputs=[video_input, is_url_checkbox, video_id_input],
                        outputs=[process_output, processed_video_id]
                    )
                
                # Вкладка временной шкалы
                with gr.Tab("Временная шкала"):
                    with gr.Row():
                        with gr.Column():
                            timeline_video_select = gr.Dropdown(
                                label="Выберите видео",
                                choices=video_ids,
                                value=video_ids[0] if video_ids else None
                            )
                            refresh_timeline_btn = gr.Button("Обновить список", variant="secondary")
                        
                        with gr.Column():
                            timeline_plot = gr.Plot(label="Временная шкала событий")
                            timeline_events = gr.Dataframe(
                                label="Визуальные события (кликните на строку для открытия видео)",
                                headers=["Время", "Описание"],
                                interactive=True,
                                wrap=True
                            )
                            video_player = gr.Video(
                                label="Видео",
                                visible=False
                            )
                    
                    # Сохраняем текущий video_id в замыкании
                    current_video_id_var = [video_ids[0] if video_ids else None]
                    
                    def update_video_id(video_id):
                        # Обновление текущего video_id
                        current_video_id_var[0] = video_id
                        return video_id
                    
                    def on_event_select(evt: gr.SelectData):
                        # Обработка выбора визуального события - открытие видео в плеере Gradio
                        if evt is None:
                            return None
                        
                        video_id = current_video_id_var[0]
                        if not video_id:
                            return None
                        
                        result_file = self.system.results_dir / f"{video_id}_full_analysis.json"
                        if not result_file.exists():
                            return None
                        
                        with open(result_file, 'r', encoding='utf-8') as f:
                            analysis = json.load(f)
                        
                        # Получаем путь к видео
                        metadata = analysis.get('metadata', {})
                        video_path = metadata.get('filename', '')
                        
                        if video_path and Path(video_path).exists():
                            # Преобразуем путь в абсолютный
                            video_path_abs = Path(video_path).resolve()
                            return gr.update(value=str(video_path_abs), visible=True)
                        
                        return None
                    
                    def update_timeline(video_id):
                        # Обновление временной шкалы и сохранение video_id
                        update_video_id(video_id)
                        return self.show_timeline(video_id)
                    
                    timeline_video_select.change(
                        fn=update_timeline,
                        inputs=[timeline_video_select],
                        outputs=[timeline_plot, timeline_events]
                    )
                    
                    timeline_events.select(
                        fn=on_event_select,
                        outputs=[video_player]
                    )
                    refresh_timeline_btn.click(
                        fn=self.refresh_video_list,
                        outputs=[timeline_video_select]
                    )
                
                # Вкладка статистики
                with gr.Tab("Статистика"):
                    with gr.Row():
                        with gr.Column():
                            stats_video_select = gr.Dropdown(
                                label="Выберите видео",
                                choices=video_ids,
                                value=video_ids[0] if video_ids else None
                            )
                            refresh_stats_btn = gr.Button("Обновить список", variant="secondary")
                            stats_plot = gr.Plot(label="Графики статистики")
                        
                        with gr.Column():
                            stats_text = gr.Textbox(
                                label="Статистика",
                                lines=20
                            )
                    
                    stats_video_select.change(
                        fn=self.show_statistics,
                        inputs=[stats_video_select],
                        outputs=[stats_plot, stats_text]
                    )
                    refresh_stats_btn.click(
                        fn=self.refresh_video_list,
                        outputs=[stats_video_select]
                    )
                
                # Вкладка тематического анализа
                with gr.Tab("Тематический анализ"):
                    topic_btn = gr.Button("Проанализировать темы", variant="primary")
                    topic_output = gr.Textbox(
                        label="Тематическое распределение",
                        lines=20
                    )
                    
                    topic_btn.click(
                        fn=self.show_topic_distribution,
                        outputs=[topic_output]
                    )
            
            # Автоматически обновляем списки видео при загрузке страницы
            interface.load(
                fn=self.refresh_both_video_lists,
                outputs=[timeline_video_select, stats_video_select]
            )
        
        return interface
    
    def launch(self, share: bool = False, server_name: str = "127.0.0.1", server_port: int = 7860):
        # Запуск интерфейса
        interface = self.create_interface()
        interface.launch(share=share, server_name=server_name, server_port=server_port)


def main():
    # Основная функция для запуска интерфейса
    system = VideoAnalysisSystem()
    interface = GradioInterface(system)
    interface.launch()


if __name__ == "__main__":
    main()

