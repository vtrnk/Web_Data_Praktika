# Основной скрипт для запуска системы анализа видео
# Запуск интерфейса py main.py
from video_analysis_system import VideoAnalysisSystem
from gradio_interface import GradioInterface


def main():
    # Инициализация системы
    system = VideoAnalysisSystem()
    
    # Запуск web интерфейса
    print("Запуск web интерфейса...")
    interface = GradioInterface(system)
    interface.launch(server_port=7860)


if __name__ == "__main__":
    main()

