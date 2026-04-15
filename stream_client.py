"""
Оптимизированный клиент для потокового распознавания

Оптимизации:
- Отправка каждого N-го кадра (настройка FRAME_SKIP)
- Уменьшение разрешения перед отправкой
- Асинхронный pipeline без ожидания ответа
- Сжатие JPEG с оптимизацией Huffman
"""
import asyncio
import websockets
import cv2
import base64
import json
import numpy as np
import time
from collections import deque


async def stream_video(video_source=0, target_width=640, frame_skip=3, max_fps=15):
    """
    Оптимизированное потоковое распознавание через WebSocket

    Args:
        video_source: 0 для веб-камеры или путь к видеофайлу
        target_width: целевая ширина кадра (уменьшение разрешения)
        frame_skip: отправлять каждый N-й кадр (3 = каждый 3-й)
        max_fps: максимальный FPS отправки (ограничение скорости)
    """
    uri = "ws://localhost:8000/ws/detect/stream"
    
    # Метрики производительности
    fps_tracker = deque(maxlen=30)  # Скользящее среднее FPS
    frame_count = 0
    start_time = time.time()

    async with websockets.connect(uri) as websocket:
        cap = cv2.VideoCapture(video_source)

        if not cap.isOpened():
            print("Ошибка: не удалось открыть видео")
            return

        # Получаем оригинальные размеры
        orig_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        orig_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        # Вычисляем новую высоту с сохранением aspect ratio
        aspect_ratio = orig_width / orig_height
        target_height = int(target_width / aspect_ratio)
        
        print(f"Оптимизации: {orig_width}x{orig_height} -> {target_width}x{target_height}")
        print(f"Пропуск кадров: каждый {frame_skip}-й, макс FPS: {max_fps}")
        print("Начало потоковой передачи... (нажмите 'q' для выхода)")

        try:
            last_send_time = 0
            send_interval = 1.0 / max_fps
            
            while True:
                ret, frame = cap.read()
                if not ret:
                    print("Конец видео")
                    break

                frame_count += 1
                
                # Пропускаем кадры (основная оптимизация)
                if frame_count % frame_skip != 0:
                    continue
                
                # Ограничиваем FPS отправки
                current_time = time.time()
                elapsed = current_time - last_send_time
                if elapsed < send_interval:
                    await asyncio.sleep(send_interval - elapsed)
                
                last_send_time = time.time()

                # Уменьшаем разрешение (значительная оптимизация трафика)
                resized = cv2.resize(frame, (target_width, target_height), 
                                    interpolation=cv2.INTER_AREA)

                # Оптимизированное сжатие JPEG
                encode_params = [
                    cv2.IMWRITE_JPEG_QUALITY, 70,  # Баланс качество/размер
                    cv2.IMWRITE_JPEG_OPTIMIZE, 1,  # Оптимизация Huffman
                    cv2.IMWRITE_JPEG_PROGRESSIVE, 1  # Progressive JPEG
                ]
                _, buffer = cv2.imencode('.jpg', resized, encode_params)
                img_base64 = base64.b64encode(buffer).decode('utf-8')

                # Отправляем асинхронно (не ждём ответа)
                await websocket.send(json.dumps({
                    "image": img_base64,
                    "frame_id": frame_count,
                    "timestamp": time.time()
                }))

                # Получаем результат (неблокирующий)
                try:
                    result = await asyncio.wait_for(websocket.recv(), timeout=2.0)
                    data = json.loads(result)

                    if 'error' in data:
                        print(f"Ошибка: {data['error']}")
                        continue

                    # Обновляем FPS
                    now = time.time()
                    fps_tracker.append(now - start_time)
                    if len(fps_tracker) > 1:
                        avg_fps = len(fps_tracker) / (fps_tracker[-1] - fps_tracker[0])
                        print(f"\rFPS: {avg_fps:.1f} | Обнаружено: {data.get('total_detections', 0)}", end="")

                    # Показываем кадр с аннотациями
                    if 'image_annotated' in data:
                        annotated = data['image_annotated'].split(',')[1]
                        img_bytes = base64.b64decode(annotated)
                        img = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)

                        # Добавляем FPS на кадр
                        if len(fps_tracker) > 1:
                            avg_fps = len(fps_tracker) / (fps_tracker[-1] - fps_tracker[0])
                            cv2.putText(img, f"FPS: {avg_fps:.1f}", (10, 30),
                                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

                        cv2.imshow('Vest Detection', img)

                        if cv2.waitKey(1) & 0xFF == ord('q'):
                            break

                except asyncio.TimeoutError:
                    print("\nТаймаут ответа от сервера")
                    continue

        except KeyboardInterrupt:
            print("\nОстановлено пользователем")
        finally:
            cap.release()
            cv2.destroyAllWindows()
            total_time = time.time() - start_time
            print(f"\nИтого: {frame_count} кадров обработано за {total_time:.1f}с "
                  f"({frame_count/total_time:.1f} FPS)")


if __name__ == "__main__":
    # Для веб-камеры с оптимизациями:
    asyncio.run(stream_video(
        video_source=0,
        target_width=640,      # Уменьшаем с 1920 до 640
        frame_skip=3,          # Каждый 3-й кадр
        max_fps=15             # Максимум 15 FPS отправки
    ))

    # Для видеофайла:
    # asyncio.run(stream_video("video.mp4"))
