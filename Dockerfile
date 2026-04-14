FROM python:3.11-slim

# Устанавливаем системные зависимости для OpenCV
RUN apt-get update || true && \
    apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    || apt-get install -y --no-install-recommends libgl1-mesa-glx libglib2.0-0 || true && \
    rm -rf /var/lib/apt/lists/*

# Рабочая директория
WORKDIR /app

# Копируем зависимости
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код и модель
COPY . .

# Создаем директорию для загружаемых файлов и статических файлов
RUN mkdir -p /tmp/uploads /app/static

# Порт
EXPOSE 8000

# Запуск
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
