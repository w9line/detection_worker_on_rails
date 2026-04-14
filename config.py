"""
Конфигурация VK бота
"""
import os
from dotenv import load_dotenv

load_dotenv()


def get_config():
    """Получение конфигурации из переменных окружения"""
    token = os.getenv("VK_TOKEN")
    group_id = os.getenv("GROUP_ID")

    if not token or not group_id:
        print("Ошибка: не установлены VK_TOKEN или GROUP_ID")
        return None

    try:
        group_id = int(group_id)
    except ValueError:
        print("Ошибка: GROUP_ID должен быть числом")
        return None

    return {"token": token, "group_id": group_id}
