"""
Конфигурация оптимизаций для потоковой обработки

Параметры для настройки производительности и качества:
- FRAME_SKIP_CLIENT: пропуск кадров на клиенте (каждый N-й кадр)
- FRAME_SKIP_SERVER: пропуск кадров на сервере (дополнительная фильтрация)
- TARGET_WIDTH: целевое разрешение для уменьшения трафика
- MAX_FPS: ограничение FPS обработки
- JPEG_QUALITY_STREAM: качество JPEG для потока (ниже = быстрее)
- JPEG_QUALITY_VIZ: качество JPEG для визуализации
- IMG_SIZE: размер изображения для YOLO (меньше = быстрее)
- USE_HALF: использование FP16 (только GPU)
"""
import os
from dotenv import load_dotenv

load_dotenv()


# Оптимизация трафика (клиент)
TARGET_WIDTH = int(os.getenv("TARGET_WIDTH", "640"))  # Уменьшение разрешения
CLIENT_FRAME_SKIP = int(os.getenv("CLIENT_FRAME_SKIP", "3"))  # Каждый 3-й кадр
CLIENT_MAX_FPS = int(os.getenv("CLIENT_MAX_FPS", "15"))  # Максимум FPS отправки
CLIENT_JPEG_QUALITY = int(os.getenv("CLIENT_JPEG_QUALITY", "70"))  # Качество сжатия клиента

# Оптимизация сервера
SERVER_FRAME_SKIP = int(os.getenv("SERVER_FRAME_SKIP", "1"))  # Дополнительный пропуск
IMG_SIZE = int(os.getenv("IMG_SIZE", "640"))  # Размер для YOLO
USE_GPU = os.getenv("USE_GPU", "false").lower() == "true"
USE_HALF = USE_GPU  # FP16 только на GPU
DEVICE = 0 if USE_GPU else "cpu"

# Качество JPEG для разных типов
STREAM_JPEG_QUALITY = int(os.getenv("STREAM_JPEG_QUALITY", "55"))  # Поток (низкое качество)
VIZ_JPEG_QUALITY = int(os.getenv("VIZ_JPEG_QUALITY", "85"))  # Визуализация

# Пороги детекции
CONF_THRESHOLD = float(os.getenv("CONF_THRESHOLD", "0.25"))
IOU_THRESHOLD = float(os.getenv("IOU_THRESHOLD", "0.45"))

# Временное сглаживание
TEMPORAL_SMOOTHING = int(os.getenv("TEMPORAL_SMOOTHING", "5"))
SMOOTHING_ALPHA = float(os.getenv("SMOOTHING_ALPHA", "0.3"))

# Вебхук при необнаружении жилета
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
WEBHOOK_NO_VEST_FRAMES = int(os.getenv("WEBHOOK_NO_VEST_FRAMES", "3"))
WEBHOOK_TIMEOUT = int(os.getenv("WEBHOOK_TIMEOUT", "10"))

# Публичный URL для ссылок на инциденты
PUBLIC_URL = os.getenv("PUBLIC_URL", "http://localhost:8000")

# Путь к модели
MODEL_PATH = os.getenv("MODEL_PATH", "best.pt")

# Хост и порт
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
RELOAD = os.getenv("RELOAD", "false").lower() == "true"


def print_config():
    """Вывод текущей конфигурации"""
    print("=" * 50)
    print("КОНФИГУРАЦИЯ ОПТИМИЗАЦИЙ")
    print("=" * 50)
    print(f"Клиент:")
    print(f"  - Разрешение: {TARGET_WIDTH}px (ширина)")
    print(f"  - Пропуск кадров: каждый {CLIENT_FRAME_SKIP}-й")
    print(f"  - Макс FPS: {CLIENT_MAX_FPS}")
    print(f"  - JPEG качество: {CLIENT_JPEG_QUALITY}")
    print(f"Сервер:")
    print(f"  - YOLO размер: {IMG_SIZE}")
    print(f"  - Устройство: {DEVICE} {'(GPU+FP16)' if USE_HALF else 'CPU'}")
    print(f"  - JPEG качество (поток): {STREAM_JPEG_QUALITY}")
    print(f"  - JPEG качество (виз): {VIZ_JPEG_QUALITY}")
    print(f"  - Пропуск кадров: каждый {SERVER_FRAME_SKIP}-й")
    print(f"Детекция:")
    print(f"  - CONF threshold: {CONF_THRESHOLD}")
    print(f"  - IoU threshold: {IOU_THRESHOLD}")
    print(f"  - Temporal smoothing: {TEMPORAL_SMOOTHING} кадров")
    print("=" * 50)
