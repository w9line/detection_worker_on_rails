# Safety Vest Detection API

REST API для детекции людей в защитных жилетах на изображениях и в потоковом видео.

## Технологии

- **FastAPI** - высокопроизводительный веб-фреймворк
- **YOLO** - модель для объектного обнаружения
- **WebSocket** - потоковая обработка в реальном времени
- **Docker** - контейнеризация

## Возможности

✅ Детекция на изображениях (JPEG, PNG)  
✅ Визуализация результатов (bounding boxes)  
✅ Потоковое распознавание через WebSocket  
✅ Автоматическая документация (Swagger/ReDoc)

## Быстрый старт

### 1. Настройка конфигурации

Скопируйте пример файла окружения и настройте его:

```bash
cp .env.example .env
```

Отредактируйте `.env` и укажите:
- `VK_TOKEN` - токен VK бота
- `GROUP_ID` - ID вашей группы VK
- `PUBLIC_URL` - публичный URL для ссылок на инциденты

### 2. Подготовьте модель

Поместите файл модели `best.pt` в корень проекта:

```bash
# Файл best.pt должен быть в той же папке, что и docker-compose.yml
ls -la best.pt
```

### 3. Сборка фронтенда (Vue 3)

```bash
cd frontend
npm install
npm run build
cd ..
```

### 4. Запуск через Docker Compose

```bash
# Запуск в фоновом режиме
docker-compose up -d

# Просмотр логоv
docker-compose logs -f detection-api

# Остановка
docker-compose down
```

Приложение доступно на http://localhost:8000

### 5. Запуск без Docker

```bash
# Установка зависимостей
pip install -r requirements.txt

# Запуск
uvicorn main:app --host 0.0.0.0 --port 8000
```

## API Endpoints

### GET `/health`
Проверка работоспособности сервиса

### GET `/classes`
Получение списка классов модели

### POST `/detect/image`
Детекция на изображении

**Request:**
- Файл изображения (multipart/form-data)

**Response:**
```json
{
  "image_width": 1920,
  "image_height": 1080,
  "detections": [
    {
      "class": "person",
      "confidence": 0.95,
      "bbox": {"x1": 100, "y1": 200, "x2": 300, "y2": 500}
    }
  ],
  "total_detections": 1
}
```

### POST `/detect/image_with_visualization`
Детекция с визуализацией

**Response:**
```json
{
  "image_base64": "...",
  "format": "jpeg"
}
```

### WebSocket `/ws/detect/stream`
Потоковое распознавание в реальном времени

**Клиент отправляет:**
```json
{
  "image": "data:image/jpeg;base64,/9j/4AAQ..."
}
```

**Сервер возвращает:**
```json
{
  "detections": [...],
  "total_detections": 2,
  "image_annotated": "data:image/jpeg;base64,/9j/4AAQ..."
}
```

## Примеры использования

### CURL - детекция изображения

```bash
curl -X POST http://localhost:8000/detect/image \
  -F "file=@test.jpg"
```

### Python - потоковое видео

```python
import asyncio
import websockets
import cv2
import base64
import json

async def stream_video():
    uri = "ws://localhost:8000/ws/detect/stream"
    
    async with websockets.connect(uri) as websocket:
        cap = cv2.VideoCapture(0)
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Кодируем кадр в base64
            _, buffer = cv2.imencode('.jpg', frame)
            img_base64 = base64.b64encode(buffer).decode('utf-8')
            
            # Отправляем на сервер
            await websocket.send(json.dumps({"image": img_base64}))
            
            # Получаем результат
            result = await websocket.recv()
            data = json.loads(result)
            print(f"Обнаружено: {data['total_detections']}")
            
            # Показываем кадр с аннотациями
            if 'image_annotated' in data:
                annotated = data['image_annotated'].split(',')[1]
                img_bytes = base64.b64decode(annotated)
                import numpy as np
                img = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
                cv2.imshow('Detection', img)
                
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
        
        cap.release()
        cv2.destroyAllWindows()

asyncio.run(stream_video())
```

## Документация

После запуска доступна автоматически:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

## Конфигурация

Переменные окружения (файл `.env`):

| Переменная | Описание | По умолчанию | Обязательно |
|------------|----------|--------------|-------------|
| `VK_TOKEN` | Токен VK бота | - | ✅ |
| `GROUP_ID` | ID группы VK | - | ✅ |
| `PUBLIC_URL` | Публичный URL для ссылок | `http://localhost:8000` | ❌ |
| `WEBHOOK_URL` | URL вебхука для уведомлений | - | ❌ |
| `MODEL_PATH` | Путь к модели YOLO | `best.pt` | ❌ |
| `USE_GPU` | Использовать GPU | `false` | ❌ |
| `HOST` | Хост сервера | `0.0.0.0` | ❌ |
| `PORT` | Порт сервера | `8000` | ❌ |

## volumes (тома)

Docker Compose использует следующие тома:

| Том | Описание |
|-----|----------|
| `./best.pt:/app/best.pt:ro` | Модель YOLO (только для чтения) |
| `./violations_videos:/app/violations_videos` | Видео нарушений |
| `./incidents.db:/app/incidents.db` | База данных инцидентов |
| `./static:/app/static` | Статические файлы (Vue build) |

## Структура проекта

```
detection_worker_on_rail/
├── best.pt              # Модель YOLO
├── main.py              # Основной код API
├── requirements.txt     # Python зависимости
├── frontend/            # Vue 3 фронтенд
│   ├── src/
│   │   ├── components/  # Vue компоненты
│   │   ├── App.vue      # Главный компонент
│   │   └── main.js      # Точка входа
│   ├── package.json
│   └── vite.config.js
├── static/              # Собранный фронтенд (билд)
├── Dockerfile          # Образ Docker
├── docker-compose.yml  # Конфигурация Docker Compose
└── README.md           # Документация
```
# blabla
