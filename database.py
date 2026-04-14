"""
Модуль для работы с базой данных инцидентов
"""
import os
import json
import sqlite3
from datetime import datetime
from typing import Optional
from contextlib import contextmanager

# Путь к БД
DB_PATH = os.getenv("DB_PATH", "incidents.db")

# Путь к хранилищу видео
VIDEO_DIR = os.getenv("VIDEO_DIR", "violations_videos")
os.makedirs(VIDEO_DIR, exist_ok=True)


@contextmanager
def get_db_connection():
    """Контекстный менеджер для подключения к БД"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    """Инициализация базы данных"""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                violation_type TEXT NOT NULL,
                person_count INTEGER DEFAULT 0,
                video_path TEXT,
                thumbnail_path TEXT,
                detections TEXT,
                status TEXT DEFAULT 'new',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        print("[DB] База данных инициализирована")


def save_incident(
    timestamp: str,
    violation_type: str,
    person_count: int,
    video_path: str,
    thumbnail_path: Optional[str] = None,
    detections: Optional[list] = None,
) -> int:
    """
    Сохранение инцидента в БД
    
    Возвращает ID сохранённого инцидента
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO incidents (timestamp, violation_type, person_count, video_path, thumbnail_path, detections)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                timestamp,
                violation_type,
                person_count,
                video_path,
                thumbnail_path,
                json.dumps(detections) if detections else None,
            ),
        )
        return cursor.lastrowid


def get_incidents(limit: int = 50, offset: int = 0) -> list:
    """
    Получение списка инцидентов (последние сначала)
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, timestamp, violation_type, person_count, video_path, 
                   thumbnail_path, detections, status, created_at
            FROM incidents
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        )
        
        incidents = []
        for row in cursor.fetchall():
            incident = dict(row)
            # Парсим JSON детекций
            if incident.get("detections"):
                try:
                    incident["detections"] = json.loads(incident["detections"])
                except:
                    incident["detections"] = []
            incidents.append(incident)
        
        return incidents


def get_incident(incident_id: int) -> Optional[dict]:
    """
    Получение одного инцидента по ID
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, timestamp, violation_type, person_count, video_path, 
                   thumbnail_path, detections, status, created_at
            FROM incidents
            WHERE id = ?
            """,
            (incident_id,),
        )
        
        row = cursor.fetchone()
        if not row:
            return None
        
        incident = dict(row)
        if incident.get("detections"):
            try:
                incident["detections"] = json.loads(incident["detections"])
            except:
                incident["detections"] = []
        
        return incident


def delete_incident(incident_id: int) -> bool:
    """
    Удаление инцидента из БД (и видео файла)
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        # Получаем путь к видео
        cursor.execute("SELECT video_path FROM incidents WHERE id = ?", (incident_id,))
        row = cursor.fetchone()
        
        if row and row["video_path"] and os.path.exists(row["video_path"]):
            os.remove(row["video_path"])
        
        # Удаляем thumbnail
        cursor.execute("SELECT thumbnail_path FROM incidents WHERE id = ?", (incident_id,))
        row = cursor.fetchone()
        if row and row["thumbnail_path"] and os.path.exists(row["thumbnail_path"]):
            os.remove(row["thumbnail_path"])
        
        # Удаляем запись
        cursor.execute("DELETE FROM incidents WHERE id = ?", (incident_id,))
        return cursor.rowcount > 0


def get_incident_video_path(incident_id: int) -> Optional[str]:
    """
    Получение пути к видео инцидента
    """
    incident = get_incident(incident_id)
    if incident and incident.get("video_path"):
        return incident["video_path"]
    return None


def count_incidents() -> int:
    """
    Общее количество инцидентов
    """
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) as count FROM incidents")
        return cursor.fetchone()["count"]
