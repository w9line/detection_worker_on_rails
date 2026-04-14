import asyncio
import base64
import json
import os
import subprocess
import tempfile
import threading
import time

import aiohttp
import cv2
import numpy as np
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from ultralytics import YOLO

from vk_bot import initialize_vk_notifier, send_violation_alert
from database import init_db, save_incident, get_incidents, get_incident, delete_incident, get_incident_video_path, count_incidents, VIDEO_DIR


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Инициализация VK бота и БД при запуске приложения"""
    print("[Startup] Инициализация VK бота для уведомлений...")
    initialize_vk_notifier()
    print("[Startup] Инициализация базы данных инцидентов...")
    init_db()
    yield
    print("[Shutdown] Остановка VK бота...")


app = FastAPI(
    title="Safety Vest Detection API",
    description="API для детекции людей в защитных жилетах с использованием YOLO",
    version="1.0.0",
    lifespan=lifespan,
)

# Загрузка модели YOLO
MODEL_PATH = os.getenv("MODEL_PATH", "best.pt")

# Определяем устройство (GPU если доступно)
DEVICE = 0 if os.getenv("USE_GPU", "false").lower() == "true" else "cpu"
USE_HALF = DEVICE != "cpu"  # FP16 только на GPU
model = YOLO(MODEL_PATH)
model.to(DEVICE)

# Параметры оптимизации
IMG_SIZE = 640  # Размер для YOLO (imgsz) - YOLO сам сделает letterbox оптимально
STREAM_JPEG_QUALITY = 65  # Снижено качество для скорости
VIZ_JPEG_QUALITY = 85  # Качество для визуализации изображений
FRAME_SKIP = 5  # Обрабатываем каждый 5-й кадр (ключевой)
CONF_THRESHOLD = 0.25  # Порог уверенности (как в Colab)
IOU_THRESHOLD = 0.45  # Порог IoU для NMS
TEMPORAL_SMOOTHING = 5  # Размер окна для сглаживания (кадров)
SMOOTHING_ALPHA = 0.3  # Коэффициент сглаживания (0-1, меньше = плавнее)

# Вебхук при необнаружении жилета
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
WEBHOOK_NO_VEST_FRAMES = 3  # Количество кадров без жилета перед вебхуком
WEBHOOK_TIMEOUT = 10  # Таймаут вебхука в секундах

# Публичный URL для ссылок на инциденты
PUBLIC_URL = os.getenv("PUBLIC_URL", "http://localhost:8000")




class DetectionSmoother:
    """
    Временное сглаживание детекций для стабильности между кадрами.
    Использует экспоненциальное скользящее среднее для bbox и confidence.
    """

    def __init__(self, alpha=SMOOTHING_ALPHA, window=TEMPORAL_SMOOTHING):
        self.alpha = alpha
        self.window = window
        self.history = []  # Буфер последних детекций

    def smooth(self, current_detections):
        """
        Сглаживание детекций.
        current_detections: список dict с полями class, confidence, bbox
        Возвращает сглаженные детекции.
        """
        self.history.append(current_detections)
        if len(self.history) > self.window:
            self.history.pop(0)

        if len(self.history) == 1:
            return current_detections

        # Сглаживание по ключу (class + примерный bbox)
        smoothed = []
        for det in current_detections:
            class_name = det["class"]
            bbox = det["bbox"]

            # Находим похожие детекции в истории
            matched_confs = [det["confidence"]]
            matched_bboxes = [
                [bbox["x1"], bbox["y1"], bbox["x2"], bbox["y2"]]
            ]

            for prev_dets in reversed(self.history[:-1]):
                best_match = None
                best_iou = 0

                for prev_det in prev_dets:
                    if prev_det["class"] != class_name:
                        continue

                    prev_bbox = prev_det["bbox"]
                    iou = self._calculate_iou(bbox, prev_bbox)

                    if iou > best_iou and iou > 0.5:
                        best_iou = iou
                        best_match = prev_det

                if best_match:
                    matched_confs.append(best_match["confidence"])
                    matched_bboxes.append(
                        [
                            best_match["bbox"]["x1"],
                            best_match["bbox"]["y1"],
                            best_match["bbox"]["x2"],
                            best_match["bbox"]["y2"],
                        ]
                    )

            # Экспоненциальное скользящее среднее
            weights = [
                self.alpha * (1 - self.alpha) ** i for i in range(len(matched_confs))
            ]
            weight_sum = sum(weights)

            smooth_conf = sum(
                c * w for c, w in zip(matched_confs, weights)
            ) / weight_sum
            smooth_bbox = [
                sum(b[i] * w for b, w in zip(matched_bboxes, weights)) / weight_sum
                for i in range(4)
            ]

            smoothed.append(
                {
                    "class": class_name,
                    "confidence": round(smooth_conf, 3),
                    "bbox": {
                        "x1": round(smooth_bbox[0], 2),
                        "y1": round(smooth_bbox[1], 2),
                        "x2": round(smooth_bbox[2], 2),
                        "y2": round(smooth_bbox[3], 2),
                    },
                }
            )

        return smoothed

    def _calculate_iou(self, bbox1, bbox2):
        """Вычисление IoU двух bounding box"""
        x1 = max(bbox1["x1"], bbox2["x1"])
        y1 = max(bbox1["y1"], bbox2["y1"])
        x2 = min(bbox1["x2"], bbox2["x2"])
        y2 = min(bbox1["y2"], bbox2["y2"])

        inter_area = max(0, x2 - x1) * max(0, y2 - y1)
        bbox1_area = (bbox1["x2"] - bbox1["x1"]) * (bbox1["y2"] - bbox1["y1"])
        bbox2_area = (bbox2["x2"] - bbox2["x1"]) * (bbox2["y2"] - bbox2["y1"])
        union_area = bbox1_area + bbox2_area - inter_area

        return inter_area / union_area if union_area > 0 else 0

    def reset(self):
        """Сброс истории"""
        self.history.clear()


async def send_no_vest_webhook(detections, image_base64, timestamp):
    """
    Отправка вебхука при необнаружении жилета.

    Формат данных:
    {
        "timestamp": "2024-01-01T12:00:00",
        "event": "no_vest_detected",
        "detections": [
            {"class": "person", "confidence": 0.95, "bbox": {...}},
            ...
        ],
        "image_base64": "data:image/jpeg;base64,..."
    }
    """
    if not WEBHOOK_URL:
        return

    payload = {
        "timestamp": timestamp,
        "event": "no_vest_detected",
        "detections": detections,
        "image_base64": f"data:image/jpeg;base64,{image_base64}",
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                WEBHOOK_URL,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=WEBHOOK_TIMEOUT),
            ) as response:
                if response.status == 200:
                    print(f"[WEBHOOK] Успешно отправлено: {timestamp}")
                else:
                    print(
                        f"[WEBHOOK] Ошибка отправки: {response.status}, {await response.text()}"
                    )
    except Exception as e:
        print(f"[WEBHOOK] Ошибка отправки вебхука: {e}")


class ViolationMerger:
    """
    Класс для слияния нарушений в один инцидент.
    Если нарушения происходят с одного видео в пределах MERGE_WINDOW секунд,
    они объединяются в один отчёт.
    """
    
    MERGE_WINDOW = 60  # секунд
    
    def __init__(self):
        self.active_incident = None  # Текущий активный инцидент
        self.last_violation_time = None  # Время последнего нарушения (time.time())
        self._finalize_timer = None  # threading.Timer для финализации
    
    def add_violation(self, frames, timestamp, person_count, detections):
        """
        Добавить нарушение. Если активно окно мерджа — добавляем к существующему,
        иначе начинаем новый инцидент.
        """
        current_time = time.time()
        
        # Проверяем нужно ли начать новый инцидент
        if (self.active_incident is None or 
            self.last_violation_time is None or
            (current_time - self.last_violation_time) > self.MERGE_WINDOW):
            # Начинаем новый инцидент
            self._finalize_current()
            self._start_new_incident(frames, timestamp, person_count, detections)
        else:
            # Добавляем к существующему инциденту
            self._merge_violation(frames, timestamp, person_count, detections)
        
        self.last_violation_time = current_time
        
        # Перезапускаем таймер финализации
        self._restart_finalize_timer()
    
    def _start_new_incident(self, frames, timestamp, person_count, detections):
        """Начать новый инцидент — сразу отправляем быстрое уведомление"""
        self.active_incident = {
            "frames": list(frames),
            "timestamp": timestamp,
            "first_timestamp": timestamp,
            "last_timestamp": timestamp,
            "max_person_count": person_count,
            "total_person_count": person_count,
            "violation_count": 1,
            "detections": [detections],
            "all_timestamps": [timestamp]
        }
        print(f"[INCIDENT] Начат новый инцидент: {timestamp}")
        
        # Мгновенное уведомление — без ссылки, просто факт нарушения
        threading.Thread(
            target=send_violation_alert,
            kwargs={
                "message": f"Нарушение: люди без защитных жилетов: {person_count}",
                "image_base64": f"data:image/jpeg;base64,{encode_to_base64(frames[-1], 80)}",
                "detections": detections,
            },
            daemon=True
        ).start()
    
    def _merge_violation(self, frames, timestamp, person_count, detections):
        """Добавить нарушение к существующему инциденту"""
        if not self.active_incident:
            return
        
        # Добавляем кадры (берём только новые — последние 30)
        new_frames = frames[-30:] if len(frames) > 30 else frames
        self.active_incident["frames"].extend(new_frames)
        
        # Обновляем метрики
        self.active_incident["last_timestamp"] = timestamp
        self.active_incident["violation_count"] += 1
        self.active_incident["total_person_count"] += person_count
        self.active_incident["max_person_count"] = max(
            self.active_incident["max_person_count"], person_count
        )
        self.active_incident["detections"].append(detections)
        self.active_incident["all_timestamps"].append(timestamp)
        
        print(f"[INCIDENT] Слияние нарушений #{self.active_incident['violation_count']}: "
              f"{len(self.active_incident['frames'])} кадров всего")
    
    def _restart_finalize_timer(self):
        """Перезапустить таймер финализации (threading.Timer)"""
        # Отменяем предыдущий таймер
        if self._finalize_timer:
            self._finalize_timer.cancel()
        
        # Создаём новый таймер
        self._finalize_timer = threading.Timer(
            self.MERGE_WINDOW + 5,
            self._finalize_current
        )
        self._finalize_timer.daemon = True
        self._finalize_timer.start()
    
    def _finalize_current(self):
        """Финализировать текущий инцидент — сохранить в БД"""
        if not self.active_incident:
            return
        
        frames = self.active_incident["frames"]
        if not frames:
            self.active_incident = None
            return
        
        # Создаём timestamp для имени файла (первое нарушение)
        timestamp = self.active_incident["timestamp"]
        max_person = self.active_incident["max_person_count"]
        violation_count = self.active_incident["violation_count"]
        total_person = self.active_incident["total_person_count"]
        
        # Берём последнее обнаружение для БД
        last_detections = self.active_incident["detections"][-1]
        
        # Сохраняем видео
        video_path = self._save_merged_video(
            frames, timestamp, violation_count, max_person
        )
        
        if video_path:
            # Сохраняем thumbnail (кадр из середины)
            thumbnail_path = video_path.replace('.mp4', '_thumb.jpg')
            mid_idx = len(frames) // 2
            cv2.imwrite(thumbnail_path, frames[mid_idx], [cv2.IMWRITE_JPEG_QUALITY, 70])
            
            # Сохраняем в БД
            incident_id = save_incident(
                timestamp=timestamp,
                violation_type="no_vest",
                person_count=max_person,
                video_path=video_path,
                thumbnail_path=thumbnail_path,
                detections=last_detections
            )

            incident_url = f"{PUBLIC_URL}/?tab=violations&incident={incident_id}"

            print(f"[INCIDENT] Сохранён инцидент #{incident_id}: "
                  f"{violation_count} нарушений, {total_person} чел. суммарно, "
                  f"{len(frames)} кадров: {video_path}")
            print(f"[INCIDENT] URL: {incident_url}")

            # Досылаем ссылку на готовое видео
            threading.Thread(
                target=send_violation_alert,
                kwargs={
                    "message": f"Видео нарушения: {incident_url}",
                    "detections": last_detections,
                },
                daemon=True
            ).start()
        
        # Очищаем активный инцидент
        self.active_incident = None
    
    def _save_merged_video(self, frames, timestamp, violation_count, max_person):
        """Сохранить видео с объединёнными нарушениями"""
        if not frames:
            return None
        
        try:
            # Ограничиваем длину видео (макс 120 кадров = 12 сек при 10 FPS)
            max_frames = 120
            if len(frames) > max_frames:
                # Равномерно сэмплируем кадры
                step = len(frames) / max_frames
                frames = [frames[int(i * step)] for i in range(max_frames)]
            
            # Генерируем имя файла
            clean_ts = timestamp.replace(':', '-').replace(' ', '_')
            filename = f"violation_{clean_ts}_{violation_count}x.mp4"
            video_path = os.path.join(VIDEO_DIR, filename)
            
            # Получаем размеры первого кадра
            height, width = frames[0].shape[:2]
            
            # Временно сохраняем в raw AVI
            temp_path = video_path.replace('.mp4', '_temp.avi')
            fourcc = cv2.VideoWriter_fourcc(*'XVID')
            fps = 10
            out = cv2.VideoWriter(temp_path, fourcc, fps, (width, height))
            
            # Записываем все кадры
            for frame in frames:
                out.write(frame)
            out.release()
            
            # Перекодируем в H.264 через ffmpeg (браузерный формат)
            h264_path = video_path.replace('.mp4', '_h264.mp4')
            result = subprocess.run(
                [
                    'ffmpeg', '-y',
                    '-i', temp_path,
                    '-c:v', 'libx264',
                    '-preset', 'fast',
                    '-crf', '23',
                    '-pix_fmt', 'yuv420p',
                    '-movflags', '+faststart',
                    h264_path
                ],
                capture_output=True,
                text=True,
                timeout=60
            )
            
            # Удаляем временный файл
            if os.path.exists(temp_path):
                os.remove(temp_path)
            
            if result.returncode == 0 and os.path.exists(h264_path):
                # Переименовываем в финальное имя
                if os.path.exists(video_path):
                    os.remove(video_path)
                os.rename(h264_path, video_path)
                print(f"[FFMPEG] Перекодировано в H.264: {video_path}")
                return video_path
            else:
                # Если ffmpeg не сработал, оставляем XVID
                print(f"[FFMPEG] Ошибка перекодировки: {result.stderr}")
                if os.path.exists(h264_path):
                    os.remove(h264_path)
                return None
            
        except FileNotFoundError:
            print("[FFMPEG] ffmpeg не найден, сохраняю без перекодировки")
            if os.path.exists(temp_path):
                os.remove(temp_path)
            return None
        except Exception as e:
            print(f"[INCIDENT] Ошибка сохранения видео: {e}")
            return None
    
    def finalize_all(self):
        """Финализировать все активные инциденты (при shutdown)"""
        if self._finalize_timer:
            self._finalize_timer.cancel()
        self._finalize_current()


# Глобальный экземпляр мерджера
violation_merger = ViolationMerger()


def save_violation_video(frames, timestamp, person_count, detections):
    """
    Сохранение видео с нарушением (обёртка для ViolationMerger)
    """
    violation_merger.add_violation(frames, timestamp, person_count, detections)


def decode_base64_image(image_base64):
    """Декодирование base64 изображения"""
    if "," in image_base64:
        image_base64 = image_base64.split(",")[1]
    img_bytes = base64.b64decode(image_base64)
    nparr = np.frombuffer(img_bytes, np.uint8)
    return cv2.imdecode(nparr, cv2.IMREAD_COLOR)


def encode_to_base64(image, quality=STREAM_JPEG_QUALITY):
    """Кодирование изображения в base64"""
    _, buffer = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return base64.b64encode(buffer).decode("utf-8")


# Классы модели (предположительно: person, vest, person_with_vest и т.д.)
CLASS_NAMES = model.names if hasattr(model, "names") else {0: "person", 1: "vest"}

# Директория для статических файлов (Vue build)
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(STATIC_DIR, exist_ok=True)

# Раздаём статику Vue
app.mount(
    "/assets", StaticFiles(directory=os.path.join(STATIC_DIR, "assets")), name="assets"
)


@app.get("/health")
async def health_check():
    """Проверка работоспособности сервиса"""
    return {"status": "ok", "model_loaded": True}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Главная страница Vue приложения"""
    index_file = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_file):
        with open(index_file, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(
        content="<h1>Frontend not built. Run npm build in frontend directory.</h1>"
    )


@app.get("/video-detect", response_class=HTMLResponse)
async def video_detect_page(request: Request):
    """Редирект на главную страницу Vue приложения"""
    index_file = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_file):
        with open(index_file, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    return HTMLResponse(
        content="<h1>Frontend not built. Run npm build in frontend directory.</h1>"
    )


@app.post("/detect/video")
async def detect_video(file: UploadFile = File(...)):
    """
    Загрузка видео для обработки в реальном времени

    - Принимает видеофайл (MP4, AVI, MOV)
    - Возвращает task_id для WebSocket стрима
    """
    try:
        # Создаём временный файл
        suffix = os.path.splitext(file.filename)[1] if file.filename else ".mp4"
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)

        # Читаем содержимое
        contents = await file.read()
        temp_file.write(contents)
        temp_file.close()

        # Генерируем task_id
        task_id = f"task_{int(time.time())}_{os.path.basename(temp_file.name)}"

        # Сохраняем путь к файлу (можно использовать для обработки)
        return {
            "task_id": task_id,
            "video_path": temp_file.name,
            "filename": file.filename,
            "message": "Видео загруено. Подключитесь к /ws/detect/video для стрима.",
        }

    except Exception as e:
        return JSONResponse(
            status_code=500, content={"error": f"Ошибка загрузки видео: {str(e)}"}
        )


@app.get("/classes")
async def get_classes():
    """Получение классов модели"""
    return {"classes": CLASS_NAMES}


@app.post("/detect/image")
async def detect_image(file: UploadFile = File(...)):
    """
    Детекция защитных жилетов на изображении

    - Принимает изображение (JPEG, PNG)
    - Возвращает обнаруженные объекты с координатами и уверенностью
    """
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if image is None:
            return JSONResponse(
                status_code=400,
                content={"error": "Не удалось декодировать изображение"},
            )

        # Инференс модели - YOLO сам делает letterbox + ресайз оптимально
        results = model(image, conf=CONF_THRESHOLD, iou=IOU_THRESHOLD, imgsz=IMG_SIZE)

        detections = []
        for result in results:
            boxes = result.boxes
            if boxes is not None:
                for box in boxes:
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    conf = float(box.conf[0])
                    cls = int(box.cls[0])
                    class_name = CLASS_NAMES.get(cls, f"class_{cls}")

                    detections.append(
                        {
                            "class": class_name,
                            "confidence": conf,
                            "bbox": {
                                "x1": round(x1, 2),
                                "y1": round(y1, 2),
                                "x2": round(x2, 2),
                                "y2": round(y2, 2),
                            },
                        }
                    )

        height, width = image.shape[:2]
        return {
            "image_width": width,
            "image_height": height,
            "detections": detections,
            "total_detections": len(detections),
        }

    except Exception as e:
        return JSONResponse(
            status_code=500, content={"error": f"Ошибка обработки: {str(e)}"}
        )


@app.post("/detect/image_with_visualization")
async def detect_image_with_viz(file: UploadFile = File(...)):
    """
    Детекция с визуализацией

    - Возвращает изображение с нарисованными bounding boxes
    """
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if image is None:
            return JSONResponse(
                status_code=400,
                content={"error": "Не удалось декодировать изображение"},
            )

        # Инференс и визуализация - YOLO сам делает letterbox
        results = model(image, conf=CONF_THRESHOLD, iou=IOU_THRESHOLD, imgsz=IMG_SIZE, verbose=False)

        # Рисуем bounding boxes с явными параметрами
        annotated_img = results[0].plot(
            conf=True,
            line_width=2,
            font_size=10,
            font="Arial.ttf",
            pil=False,
            img=None,
            labels=True,
            boxes=True,
            probs=True,
        )

        # Кодируем в JPEG
        _, buffer = cv2.imencode(".jpg", annotated_img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        img_base64 = base64.b64encode(buffer).decode("utf-8")

        return {"image_base64": img_base64, "format": "jpeg"}

    except Exception as e:
        return JSONResponse(
            status_code=500, content={"error": f"Ошибка обработки: {str(e)}"}
        )


@app.websocket("/ws/detect/stream")
async def detect_stream(websocket: WebSocket):
    """
    WebSocket для потокового распознавания в реальном времени
    """
    await websocket.accept()

    frame_counter = 0
    smoother = DetectionSmoother(alpha=SMOOTHING_ALPHA, window=TEMPORAL_SMOOTHING)
    no_vest_frame_count = 0  # Счётчик кадров без жилета
    last_result = {"detections": [], "total_detections": 0, "image_annotated": ""}
    violation_buffer = []  # Буфер кадров для сохранения видео
    VIOLATION_MAX_FRAMES = 50  # Макс кадров в видео нарушения (~5 сек при 10 FPS)

    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            frame_counter += 1

            image_base64 = message.get("image")
            if not image_base64:
                await websocket.send_json({"error": "Отсутствует поле 'image'"})
                continue

            # Пропускаем кадры для увеличения FPS
            if frame_counter % FRAME_SKIP != 0:
                await websocket.send_json(last_result)
                continue

            image = decode_base64_image(image_base64)
            if image is None:
                await websocket.send_json({"error": "Не удалось декодировать кадр"})
                continue

            # Инференс - YOLO сам делает letterbox + ресайз
            results = model(
                image, conf=CONF_THRESHOLD, iou=IOU_THRESHOLD, imgsz=IMG_SIZE, verbose=False, half=USE_HALF
            )

            detections = []
            boxes = results[0].boxes
            if boxes is not None:
                for box in boxes:
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    conf = float(box.conf[0])
                    cls = int(box.cls[0])
                    detections.append(
                        {
                            "class": CLASS_NAMES.get(cls, f"class_{cls}"),
                            "confidence": conf,
                            "bbox": {
                                "x1": round(x1, 2),
                                "y1": round(y1, 2),
                                "x2": round(x2, 2),
                                "y2": round(y2, 2),
                            },
                        }
                    )

            # Применяем временное сглаживание
            smoothed_detections = smoother.smooth(detections)

            # DEBUG: Логируем детекции
            if smoothed_detections:
                print(f"[DEBUG] Классы: {[d['class'] for d in smoothed_detections]}")

            # Проверяем наличие жилета
            has_vest = any(
                d["class"].lower() == "vest" for d in smoothed_detections
            )

            # Считаем людей БЕЗ жилета (класс no-vest)
            person_count = sum(
                1 for d in smoothed_detections
                if d["class"].lower() == "no-vest"
            )

            if not has_vest and person_count > 0:
                no_vest_frame_count += 1
                print(f"[DEBUG] Без жилета: {person_count} чел, кадр #{no_vest_frame_count}")
                
                # Добавляем кадр в буфер нарушения
                violation_buffer.append(image.copy())
                if len(violation_buffer) > VIOLATION_MAX_FRAMES:
                    violation_buffer.pop(0)

                # Если достаточно кадров без жилета — отправляем уведомления
                if no_vest_frame_count >= WEBHOOK_NO_VEST_FRAMES:
                    # Кодируем изображение
                    _, img_buffer = cv2.imencode(
                        ".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 80]
                    )
                    img_base64 = base64.b64encode(img_buffer).decode("utf-8")
                    timestamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())

                    print(f"[DEBUG] person_count={person_count}, all_classes={[d['class'] for d in smoothed_detections]}")

                    # Отправляем вебхук (если настроен)
                    if WEBHOOK_URL:
                        asyncio.create_task(
                            send_no_vest_webhook(
                                smoothed_detections, img_base64, timestamp
                            )
                        )

                    # Сохраняем видео с нарушением (мерджер сам отправит уведомление со ссылкой)
                    save_violation_video(
                        violation_buffer.copy(),
                        timestamp,
                        person_count,
                        smoothed_detections
                    )

                    no_vest_frame_count = 0  # Сброс после отправки
                    violation_buffer.clear()  # Очистка буфера
            else:
                no_vest_frame_count = 0  # Сброс при обнаружении жилета
                # Оставляем только последние 10 кадров для контекста
                violation_buffer = violation_buffer[-10:] if violation_buffer else []

            # Визуализация + кодирование
            annotated_img = results[0].plot()
            annotated_base64 = encode_to_base64(
                annotated_img, quality=STREAM_JPEG_QUALITY
            )

            last_result = {
                "detections": smoothed_detections,
                "total_detections": len(smoothed_detections),
                "image_annotated": f"data:image/jpeg;base64,{annotated_base64}",
            }
            await websocket.send_json(last_result)

    except WebSocketDisconnect:
        print("Клиент отключился")
    except Exception as e:
        print(f"Ошибка: {e}")
        try:
            await websocket.send_json({"error": str(e)})
        except:
            pass


@app.websocket("/ws/detect/video/{task_id}")
async def detect_video_stream(websocket: WebSocket, task_id: str):
    """
    WebSocket для стриминга обработанного видео

    - Сервер читает видеофайл и отправляет кадры с детекциями
    - Клиент получает аннотированное видео в реальном времени
    """
    await websocket.accept()

    # Находим видеофайл (можно доработать хранение)
    # Для простоты - клиент отправит путь при подключении
    try:
        # Ждем сообщение с путем к видео
        data = await websocket.receive_text()
        message = json.loads(data)
        video_path = message.get("video_path")

        if not video_path or not os.path.exists(video_path):
            await websocket.send_json({"error": "Видеофайл не найден"})
            return

        # Открываем видео
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            await websocket.send_json({"error": "Не удалось открыть видео"})
            return

        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        # Отправляем информацию о видео
        await websocket.send_json(
            {
                "status": "processing",
                "fps": fps,
                "total_frames": total_frames,
                "width": width,
                "height": height,
            }
        )

        frame_count = 0
        smoother = DetectionSmoother(alpha=SMOOTHING_ALPHA, window=TEMPORAL_SMOOTHING)
        no_vest_frame_count = 0  # Счётчик кадров без жилета
        violation_buffer = []  # Буфер кадров для сохранения видео
        VIOLATION_MAX_FRAMES = 50  # Макс кадров в видео нарушения
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break

                frame_count += 1

                # Пропускаем кадры
                if frame_count % FRAME_SKIP != 0:
                    continue

                # Инференс - YOLO сам делает letterbox + ресайз
                results = model(
                    frame, conf=CONF_THRESHOLD, iou=IOU_THRESHOLD, imgsz=IMG_SIZE, verbose=False, half=USE_HALF
                )

                # Получаем детекции
                detections = []
                for result in results:
                    boxes = result.boxes
                    if boxes is not None:
                        for box in boxes:
                            x1, y1, x2, y2 = box.xyxy[0].tolist()
                            conf = float(box.conf[0])
                            cls = int(box.cls[0])
                            class_name = CLASS_NAMES.get(cls, f"class_{cls}")

                            detections.append(
                                {
                                    "class": class_name,
                                    "confidence": conf,
                                    "bbox": {
                                        "x1": round(x1, 2),
                                        "y1": round(y1, 2),
                                        "x2": round(x2, 2),
                                        "y2": round(y2, 2),
                                    },
                                }
                            )

                # Применяем временное сглаживание
                smoothed_detections = smoother.smooth(detections)

                # DEBUG: Логируем детекции
                if smoothed_detections:
                    print(f"[DEBUG] Классы: {[d['class'] for d in smoothed_detections]}")

                # Проверяем наличие жилета (класс "vest")
                has_vest = any(
                    d["class"].lower() == "vest" for d in smoothed_detections
                )

                # Считаем людей БЕЗ жилета (класс "no-vest")
                person_count = sum(
                    1 for d in smoothed_detections
                    if d["class"].lower() == "no-vest"
                )

                if not has_vest and person_count > 0:
                    no_vest_frame_count += 1
                    print(f"[DEBUG] Без жилета: {person_count} чел, кадр #{no_vest_frame_count}")
                    
                    # Добавляем кадр в буфер нарушения
                    violation_buffer.append(frame.copy())
                    if len(violation_buffer) > VIOLATION_MAX_FRAMES:
                        violation_buffer.pop(0)

                    # Если достаточно кадров без жилета — отправляем уведомления
                    if no_vest_frame_count >= WEBHOOK_NO_VEST_FRAMES:
                        # Кодируем кадр
                        _, img_buffer = cv2.imencode(
                            ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80]
                        )
                        img_base64 = base64.b64encode(img_buffer).decode("utf-8")
                        timestamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())

                        print(f"[DEBUG] person_count={person_count}, all_classes={[d['class'] for d in smoothed_detections]}")

                        # Отправляем вебхук (если настроен)
                        if WEBHOOK_URL:
                            asyncio.create_task(
                                send_no_vest_webhook(
                                    smoothed_detections, img_base64, timestamp
                                )
                            )

                        # Сохраняем видео с нарушением (мерджер сам отправит уведомление со ссылкой)
                        save_violation_video(
                            violation_buffer.copy(),
                            timestamp,
                            person_count,
                            smoothed_detections
                        )

                        no_vest_frame_count = 0  # Сброс после отправки
                        violation_buffer.clear()  # Очистка буфера
                else:
                    no_vest_frame_count = 0  # Сброс при обнаружении жилета
                    # Оставляем только последние 10 кадров для контекста
                    violation_buffer = violation_buffer[-10:] if violation_buffer else []

                # Визуализация + кодирование
                annotated_img = results[0].plot()
                annotated_base64 = encode_to_base64(
                    annotated_img, quality=STREAM_JPEG_QUALITY
                )

                # Отправляем кадр
                await websocket.send_json(
                    {
                        "frame": frame_count,
                        "total_frames": total_frames,
                        "detections": smoothed_detections,
                        "total_detections": len(smoothed_detections),
                        "image": f"data:image/jpeg;base64,{annotated_base64}",
                    }
                )

                # Контролируем скорость (чтобы не отправлять быстрее FPS)
                if fps > 0:
                    await asyncio.sleep(1.0 / fps)

        except WebSocketDisconnect:
            print("Клиент отключился во время стриминга видео")
        finally:
            cap.release()
            # Удаляем временный файл
            try:
                os.unlink(video_path)
            except:
                pass

        await websocket.send_json(
            {"status": "completed", "frames_processed": frame_count}
        )

    except Exception as e:
        print(f"Ошибка обработки видео: {e}")
        try:
            await websocket.send_json({"error": str(e)})
        except:
            pass


# ==================== API endpoints для инцидентов ====================


@app.get("/api/incidents")
async def api_get_incidents(limit: int = 50, offset: int = 0):
    """
    Получение списка инцидентов
    
    - limit: количество записей (по умолчанию 50)
    - offset: смещение для пагинации
    """
    incidents = get_incidents(limit=limit, offset=offset)
    total = count_incidents()
    
    return {
        "incidents": incidents,
        "total": total,
        "limit": limit,
        "offset": offset
    }


@app.get("/api/incidents/{incident_id}")
async def api_get_incident(incident_id: int):
    """
    Получение информации об одном инциденте
    """
    incident = get_incident(incident_id)
    
    if not incident:
        return JSONResponse(
            status_code=404,
            content={"error": "Инцидент не найден"}
        )
    
    return incident


@app.get("/api/incidents/{incident_id}/video")
async def api_get_incident_video(incident_id: int):
    """
    Получение видео инцидента
    
    Возвращает видеофайл для просмотра
    """
    video_path = get_incident_video_path(incident_id)
    
    if not video_path or not os.path.exists(video_path):
        return JSONResponse(
            status_code=404,
            content={"error": "Видео не найдено"}
        )
    
    return FileResponse(
        video_path,
        media_type="video/mp4",
        filename=f"incident_{incident_id}.mp4"
    )


@app.get("/api/incidents/{incident_id}/thumbnail")
async def api_get_incident_thumbnail(incident_id: int):
    """
    Получение thumbnail инцидента
    
    Возвращает изображение-превью инцидента
    """
    incident = get_incident(incident_id)
    
    if not incident:
        return JSONResponse(
            status_code=404,
            content={"error": "Инцидент не найден"}
        )
    
    thumbnail_path = incident.get("thumbnail_path")
    
    if not thumbnail_path or not os.path.exists(thumbnail_path):
        return JSONResponse(
            status_code=404,
            content={"error": "Thumbnail не найден"}
        )
    
    return FileResponse(
        thumbnail_path,
        media_type="image/jpeg"
    )


@app.delete("/api/incidents/{incident_id}")
async def api_delete_incident(incident_id: int):
    """
    Удаление инцидента
    
    Удаляет инцидент из БД и видео с диска
    """
    success = delete_incident(incident_id)
    
    if success:
        return {"status": "ok", "message": "Инцидент удалён"}
    else:
        return JSONResponse(
            status_code=404,
            content={"error": "Инцидент не найден"}
        )


@app.get("/api/incidents/stats")
async def api_get_incidents_stats():
    """
    Получение статистики инцидентов
    """
    total = count_incidents()
    
    return {
        "total_incidents": total,
        "video_dir": VIDEO_DIR
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("RELOAD", "false").lower() == "true",
    )
