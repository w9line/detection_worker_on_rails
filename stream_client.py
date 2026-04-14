"""
Пример клиента для потокового распознавания
"""
import asyncio
import websockets
import cv2
import base64
import json
import numpy as np


async def stream_video(video_source=0):
    """
    Потоковое распознавание через WebSocket
    
    Args:
        video_source: 0 для веб-камеры или путь к видеофайлу
    """
    uri = "ws://localhost:8000/ws/detect/stream"
    
    async with websockets.connect(uri) as websocket:
        cap = cv2.VideoCapture(video_source)
        
        if not cap.isOpened():
            print("Ошибка: не удалось открыть видео")
            return
        
        print("Начало потоковой передачи...")
        print("Нажмите 'q' для выхода")
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    print("Конец видео")
                    break
                
                # Кодируем кадр в base64
                _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                img_base64 = base64.b64encode(buffer).decode('utf-8')
                
                # Отправляем на сервер
                await websocket.send(json.dumps({"image": img_base64}))
                
                # Получаем результат
                result = await websocket.recv()
                data = json.loads(result)
                
                if 'error' in data:
                    print(f"Ошибка: {data['error']}")
                    continue
                
                print(f"Обнаружено объектов: {data['total_detections']}")
                
                # Показываем кадр с аннотациями
                if 'image_annotated' in data:
                    # Извлекаем base64 (убираем data URI префикс)
                    annotated = data['image_annotated'].split(',')[1]
                    img_bytes = base64.b64decode(annotated)
                    img = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
                    
                    cv2.imshow('Vest Detection', img)
                    
                    if cv2.waitKey(1) & 0xFF == ord('q'):
                        break
                        
        except KeyboardInterrupt:
            print("\nОстановлено пользователем")
        finally:
            cap.release()
            cv2.destroyAllWindows()


if __name__ == "__main__":
    # Для веб-камеры:
    asyncio.run(stream_video(0))
    
    # Для видеофайла:
    # asyncio.run(stream_video("video.mp4"))
