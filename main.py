from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
import numpy as np
import cv2
import base64
import json
from ultralytics import YOLO
import os
import tempfile
import asyncio
import time

app = FastAPI(
    title="Safety Vest Detection API",
    description="API для детекции людей в защитных жилетах с использованием YOLO",
    version="1.0.0"
)

# Загрузка модели YOLO
MODEL_PATH = os.getenv("MODEL_PATH", "best.pt")
model = YOLO(MODEL_PATH)

# Классы модели (предположительно: person, vest, person_with_vest и т.д.)
CLASS_NAMES = model.names if hasattr(model, 'names') else {0: "person", 1: "vest"}

# Директория для статических файлов
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(STATIC_DIR, exist_ok=True)


@app.get("/health")
async def health_check():
    """Проверка работоспособности сервиса"""
    return {"status": "ok", "model_loaded": True}


@app.get("/video-detect", response_class=HTMLResponse)
async def video_detect_page(request: Request):
    """Страница для загрузки видео и отображения детекций в реальном времени"""
    with open(os.path.join(STATIC_DIR, "index.html"), "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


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
            "message": "Видео загруено. Подключитесь к /ws/detect/video для стрима."
        }
    
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Ошибка загрузки видео: {str(e)}"}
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
                content={"error": "Не удалось декодировать изображение"}
            )
        
        # Инференс модели
        results = model(image, conf=0.5, iou=0.45)
        
        detections = []
        for result in results:
            boxes = result.boxes
            if boxes is not None:
                for box in boxes:
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    conf = float(box.conf[0])
                    cls = int(box.cls[0])
                    class_name = CLASS_NAMES.get(cls, f"class_{cls}")
                    
                    detections.append({
                        "class": class_name,
                        "confidence": conf,
                        "bbox": {
                            "x1": round(x1, 2),
                            "y1": round(y1, 2),
                            "x2": round(x2, 2),
                            "y2": round(y2, 2)
                        }
                    })
        
        height, width = image.shape[:2]
        return {
            "image_width": width,
            "image_height": height,
            "detections": detections,
            "total_detections": len(detections)
        }
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Ошибка обработки: {str(e)}"}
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
                content={"error": "Не удалось декодировать изображение"}
            )
        
        # Инференс и визуализация
        results = model(image, conf=0.5, iou=0.45)
        
        # Рисуем bounding boxes
        annotated_img = results[0].plot()
        
        # Кодируем в JPEG
        _, buffer = cv2.imencode('.jpg', annotated_img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        img_base64 = base64.b64encode(buffer).decode('utf-8')
        
        return {
            "image_base64": img_base64,
            "format": "jpeg"
        }
        
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Ошибка обработки: {str(e)}"}
        )


@app.websocket("/ws/detect/stream")
async def detect_stream(websocket: WebSocket):
    """
    WebSocket для потокового распознавания в реальном времени

    - Клиент отправляет кадры в формате base64 JPEG
    - Сервер возвращает检测结果 с bounding boxes
    """
    await websocket.accept()

    try:
        while True:
            # Получаем кадр от клиента
            data = await websocket.receive_text()
            message = json.loads(data)

            # Извлекаем base64 изображение
            image_base64 = message.get("image")
            if not image_base64:
                await websocket.send_json({"error": "Отсутствует поле 'image'"})
                continue

            # Декодируем изображение
            try:
                if ',' in image_base64:
                    image_base64 = image_base64.split(',')[1]

                img_bytes = base64.b64decode(image_base64)
                nparr = np.frombuffer(img_bytes, np.uint8)
                image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

                if image is None:
                    await websocket.send_json({"error": "Не удалось декодировать кадр"})
                    continue

            except Exception as e:
                await websocket.send_json({"error": f"Ошибка декодирования: {str(e)}"})
                continue

            # Инференс модели
            results = model(image, conf=0.5, iou=0.45, verbose=False)

            detections = []
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for box in boxes:
                        x1, y1, x2, y2 = box.xyxy[0].tolist()
                        conf = float(box.conf[0])
                        cls = int(box.cls[0])
                        class_name = CLASS_NAMES.get(cls, f"class_{cls}")

                        detections.append({
                            "class": class_name,
                            "confidence": conf,
                            "bbox": {
                                "x1": round(x1, 2),
                                "y1": round(y1, 2),
                                "x2": round(x2, 2),
                                "y2": round(y2, 2)
                            }
                        })

            # Рисуем bounding boxes для визуализации
            annotated_img = results[0].plot()
            _, buffer = cv2.imencode('.jpg', annotated_img, [cv2.IMWRITE_JPEG_QUALITY, 85])
            annotated_base64 = base64.b64encode(buffer).decode('utf-8')

            # Отправляем результат
            await websocket.send_json({
                "detections": detections,
                "total_detections": len(detections),
                "image_annotated": f"data:image/jpeg;base64,{annotated_base64}"
            })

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
        await websocket.send_json({
            "status": "processing",
            "fps": fps,
            "total_frames": total_frames,
            "width": width,
            "height": height
        })
        
        frame_count = 0
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Инференс модели
                results = model(frame, conf=0.5, iou=0.45, verbose=False)
                
                # Рисуем bounding boxes
                annotated_img = results[0].plot()
                
                # Кодируем в JPEG
                _, buffer = cv2.imencode('.jpg', annotated_img, [cv2.IMWRITE_JPEG_QUALITY, 85])
                annotated_base64 = base64.b64encode(buffer).decode('utf-8')
                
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
                            
                            detections.append({
                                "class": class_name,
                                "confidence": conf,
                                "bbox": {
                                    "x1": round(x1, 2),
                                    "y1": round(y1, 2),
                                    "x2": round(x2, 2),
                                    "y2": round(y2, 2)
                                }
                            })
                
                # Отправляем кадр
                await websocket.send_json({
                    "frame": frame_count,
                    "total_frames": total_frames,
                    "detections": detections,
                    "total_detections": len(detections),
                    "image": f"data:image/jpeg;base64,{annotated_base64}"
                })
                
                frame_count += 1
                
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
        
        await websocket.send_json({
            "status": "completed",
            "frames_processed": frame_count
        })
    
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
        reload=os.getenv("RELOAD", "false").lower() == "true"
    )
