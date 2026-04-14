import asyncio
import base64
import json
import os
import tempfile
import time

import aiohttp
import cv2
import numpy as np
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from ultralytics import YOLO

from vk_bot import initialize_vk_notifier, send_violation_alert


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Инициализация VK бота при запуске приложения"""
    print("[Startup] Инициализация VK бота для уведомлений...")
    initialize_vk_notifier()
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

                    # Отправляем уведомление через VK бота
                    print(f"[DEBUG] Отправляю VK уведомление!")
                    send_violation_alert(
                        message=f"⚠️ Обнаружено нарушение!\nЛюди без защитных жилетов: {person_count}",
                        image_base64=f"data:image/jpeg;base64,{img_base64}",
                        detections=smoothed_detections,
                    )

                    no_vest_frame_count = 0  # Сброс после отправки
            else:
                no_vest_frame_count = 0  # Сброс при обнаружении жилета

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

                        # Отправляем уведомление через VK бота
                        print(f"[DEBUG] Отправляю VK уведомление!")
                        send_violation_alert(
                            message=f"⚠️ Обнаружено нарушение!\nЛюди без защитных жилетов: {person_count}",
                            image_base64=f"data:image/jpeg;base64,{img_base64}",
                            detections=smoothed_detections,
                        )

                        no_vest_frame_count = 0  # Сброс после отправки
                else:
                    no_vest_frame_count = 0  # Сброс при обнаружении жилета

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


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("RELOAD", "false").lower() == "true",
    )
