FROM python:3.12-slim

# Установка рабочей директории
WORKDIR /app

# Копирование файла зависимостей
COPY requirements.txt .

# Установка Python зависимостей
RUN pip install --no-cache-dir -r requirements.txt

# Копирование всего кода приложения
COPY . .

# Создание директории для базы данных (если нужно)
RUN mkdir -p /app/data

# Установка переменной окружения для базы данных по умолчанию
ENV DATABASE_PATH=/app/data/retro.db

# Запуск бота
CMD ["python", "main.py"]

