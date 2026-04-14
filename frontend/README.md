# Frontend для Detection Worker

Vue 3 фронтенд для стриминга видео с детекцией YOLO.

## Установка и запуск

```bash
# Установка зависимостей
npm install

# Запуск dev сервера (с прокси на backend)
npm run dev

# Сборка для продакшена (билд падает в ../static)
npm run build
```

## Продакшен

После сборки файлы попадают в `/static` директорию проекта.
Backend (FastAPI) автоматически раздаёт статику.

```bash
# Из корня проекта
cd frontend
npm install
npm run build

# Запуск backend
cd ..
python main.py
```
