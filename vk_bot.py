"""
VK бот для уведомлений о людях без жилетов
"""
import base64
import io
import sys
import threading
import time
import traceback

import requests
import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from vk_api.utils import get_random_id

from config import get_config


class VKNotifier:
    """Класс для отправки уведомлений через VK бота"""

    def __init__(self):
        print("[VK Bot] Инициализация VKNotifier...")
        self.config = get_config()
        if not self.config:
            print("[VK Bot] ОШИБКА: config пустой!")
            raise ValueError("Не удалось загрузить конфигурацию VK")
        
        print(f"[VK Bot] Token: {self.config['token'][:10]}...")
        print(f"[VK Bot] Group ID: {self.config['group_id']}")
        
        self.vk_session = vk_api.VkApi(token=self.config["token"])
        self.vk = self.vk_session.get_api()
        self.longpoll = None
        self.is_running = False
        self.subscribers = set()
        self.notification_cooldown = 30  # секунд
        self.last_notification_time = 0
        
        # Проверка токена
        try:
            user_info = self.vk.users.get(user_ids=0)
            print(f"[VK Bot] Токен валиден, user: {user_info}")
        except Exception as e:
            print(f"[VK Bot] ОШИБКА проверки токена: {e}")

    def initialize_longpoll(self):
        """Инициализация LongPoll для обработки сообщений"""
        try:
            print("[VK Bot] Инициализация LongPoll...")
            self.longpoll = VkBotLongPoll(
                self.vk_session, self.config["group_id"]
            )
            print("[VK Bot] LongPoll успешно инициализирован")
        except vk_api.exceptions.ApiError as e:
            print(f"[VK Bot] ОШИБКА LongPoll API: {e}")
            if "longpoll for this group is not enabled" in str(e).lower():
                print("[VK Bot] LongPoll не включён! Включите в: Управление -> Работа с API -> Long Poll API")
            raise
        except Exception as e:
            print(f"[VK Bot] ОШИБКА LongPoll: {e}")
            raise

    def add_subscriber(self, peer_id):
        """Добавить подписчика для рассылки"""
        self.subscribers.add(peer_id)
        print(f"[VK Bot] ✅ Добавлен подписчик: {peer_id}. Всего: {len(self.subscribers)}")

    def remove_subscriber(self, peer_id):
        """Удалить подписчика"""
        self.subscribers.discard(peer_id)
        print(f"[VK Bot] ❌ Удалён подписчик: {peer_id}. Всего: {len(self.subscribers)}")

    def _send_image(self, peer_id, image_base64):
        """Отправка изображения через VK Messages"""
        try:
            print(f"[VK Bot] Отправка фото для {peer_id}...")
            
            if "," in image_base64:
                image_base64 = image_base64.split(",")[1]
            img_bytes = base64.b64decode(image_base64)
            print(f"[VK Bot] Размер фото: {len(img_bytes)} байт")

            # Получаем URL для загрузки
            upload_url = self.vk.photos.getMessagesUploadServer()["upload_url"]

            # Загружаем фото
            response = requests.post(
                upload_url,
                files={"photo": ("violation.jpg", io.BytesIO(img_bytes), "image/jpeg")}
            )
            upload_data = response.json()
            print(f"[VK Bot] Upload response: {upload_data}")

            # Сохраняем фото
            photo = self.vk.photos.saveMessagesPhoto(
                server=upload_data["server"],
                photo=upload_data["photo"],
                hash=upload_data["hash"],
            )
            print(f"[VK Bot] Photo saved: {photo}")

            # Отправляем фото как attachment
            self.vk.messages.send(
                peer_id=peer_id,
                attachment=f"photo{photo[0]['owner_id']}_{photo[0]['id']}",
                random_id=get_random_id(),
            )
            print(f"[VK Bot] ✅ Фото отправлено для {peer_id}")

        except Exception as e:
            print(f"[VK Bot] ❌ Ошибка отправки фото: {e}")
            traceback.print_exc()

    def send_notification(
        self, message, image_base64=None, detections=None
    ):
        """Отправка уведомления всем подписчикам"""
        print(f"[VK Bot] ===== send_notification вызван =====")
        print(f"[VK Bot] Подписчиков: {len(self.subscribers)}")
        print(f"[VK Bot] Есть фото: {image_base64 is not None}")
        print(f"[VK Bot] Детекций: {len(detections) if detections else 0}")
        
        # Проверка кулдауна
        current_time = time.time()
        time_since_last = current_time - self.last_notification_time
        print(f"[VK Bot] Прошло времени с последнего: {time_since_last:.1f}с (кулдаун: {self.notification_cooldown}с)")
        
        if time_since_last < self.notification_cooldown:
            print(f"[VK Bot] ⏳ Кулдаун! Пропуск уведомления (осталось {self.notification_cooldown - time_since_last:.0f}с)")
            return

        if not self.subscribers:
            print("[VK Bot] ⚠️ НЕТ подписчиков! Уведомление не отправлено.")
            return

        # Формируем сообщение
        full_message = message
        if detections:
            no_vest_count = sum(
                1 for d in detections if d.get("class", "").lower() == "no-vest"
            )
            vest_count = sum(
                1 for d in detections if d.get("class", "").lower() == "vest"
            )
            if no_vest_count > 0:
                full_message += f"\n👥 Без жилетов: {no_vest_count}"
            if vest_count > 0:
                full_message += f"\n🦺 В жилетах: {vest_count}"
        
        print(f"[VK Bot] Сообщение: {full_message[:100]}...")

        # Отправляем каждому подписчику
        sent_count = 0
        for peer_id in list(self.subscribers):
            try:
                print(f"[VK Bot] Отправка для peer_id={peer_id}...")
                
                # Текст
                self.vk.messages.send(
                    peer_id=peer_id,
                    message=full_message,
                    random_id=get_random_id(),
                )
                print(f"[VK Bot] ✅ Текст отправлен для {peer_id}")
                
                # Фото
                if image_base64:
                    self._send_image(peer_id, image_base64)
                
                sent_count += 1
            except Exception as e:
                print(f"[VK Bot] ❌ Ошибка для {peer_id}: {e}")
                traceback.print_exc()
                self.remove_subscriber(peer_id)

        if sent_count > 0:
            self.last_notification_time = current_time
            print(f"[VK Bot] ✅ Уведомление отправлено для {sent_count} подписчиков")
        else:
            print("[VK Bot] ❌ Не удалось отправить ни одного уведомления")

    def start_bot(self):
        """Запуск бота в отдельном потоке"""
        if not self.longpoll:
            self.initialize_longpoll()

        self.is_running = True
        bot_thread = threading.Thread(target=self._run_bot, daemon=True)
        bot_thread.start()
        print("[VK Bot] 🤖 Бот запущен в отдельном потоке")

    def _run_bot(self):
        """Основной цикл бота"""
        print("[VK Bot] 📡 Слушаю события...")

        for event in self.longpoll.listen():
            if not self.is_running:
                break

            if event.type == VkBotEventType.MESSAGE_NEW:
                try:
                    peer_id = event.obj.message["peer_id"]
                    text = event.obj.message["text"].strip().lower()

                    print(f"[VK Bot] 💬 Сообщение '{text}' от {peer_id}")

                    # Обработка команд
                    if text in ["привет", "начать", "hi", "start"]:
                        self._handle_start(peer_id)
                    elif text in ["стоп", "stop", "отписаться"]:
                        self._handle_stop(peer_id)
                    elif text in ["помощь", "help", "хелп"]:
                        self._handle_help(peer_id)
                    elif text in ["подписаться", "subscribe"]:
                        self._handle_subscribe(peer_id)
                    else:
                        # Эхо для тестирования
                        self.vk.messages.send(
                            peer_id=peer_id,
                            message=f"Эхо: '{text}'. Напишите 'привет' для подписки.",
                            random_id=get_random_id(),
                        )

                except Exception as e:
                    print(f"[VK Bot] Ошибка обработки сообщения: {e}")
                    traceback.print_exc()

    def _handle_start(self, peer_id):
        """Обработка команды старта"""
        self.add_subscriber(peer_id)
        self.vk.messages.send(
            peer_id=peer_id,
            message=(
                "Привет! Я бот для уведомлений о нарушениях техники безопасности.\n\n"
                "Я буду отправлять вам уведомления, когда обнаружу людей без защитных жилетов.\n\n"
                "Команды:\n"
                "• подписписаться - получать уведомления\n"
                "• отписаться - перестать получать уведомления\n"
                "• помощь - справка по командам"
            ),
            random_id=get_random_id(),
        )

    def _handle_stop(self, peer_id):
        """Обработка команды остановки"""
        self.remove_subscriber(peer_id)
        self.vk.messages.send(
            peer_id=peer_id,
            message="Вы отписались от уведомлений о нарушениях.",
            random_id=get_random_id(),
        )

    def _handle_help(self, peer_id):
        """Обработка команды помощи"""
        self.vk.messages.send(
            peer_id=peer_id,
            message=(
                "Доступные команды:\n"
                "• привет/начать/start - начать работу\n"
                "• подписписаться - получать уведомления о нарушениях\n"
                "• отписаться/стоп/stop - перестать получать уведомления\n"
                "• помощь/help - эта справка"
            ),
            random_id=get_random_id(),
        )

    def _handle_subscribe(self, peer_id):
        """Обработка команды подписки"""
        self.add_subscriber(peer_id)
        self.vk.messages.send(
            peer_id=peer_id,
            message="✅ Вы подписаны на уведомления о нарушениях техники безопасности!",
            random_id=get_random_id(),
        )

    def stop_bot(self):
        """Остановка бота"""
        self.is_running = False
        print("[VK Bot] Бот остановлен")


# Глобальный экземпляр нотификатора
vk_notifier = None


def initialize_vk_notifier():
    """Инициализация глобального нотификатора"""
    global vk_notifier
    print("[VK Bot] ===== initialize_vk_notifier вызван =====")
    try:
        vk_notifier = VKNotifier()
        vk_notifier.initialize_longpoll()
        vk_notifier.start_bot()
        print("[VK Bot] ✅ Нотификатор успешно инициализирован")
        return True
    except Exception as e:
        print(f"[VK Bot] ❌ Ошибка инициализации нотификатора: {e}")
        traceback.print_exc()
        vk_notifier = None
        return False


def send_violation_alert(message, image_base64=None, detections=None):
    """Отправка уведомления о нарушении"""
    print(f"[VK Bot] ===== send_violation_alert вызван =====")
    print(f"[VK Bot] vk_notifier: {'OK' if vk_notifier else 'None'}")
    
    if vk_notifier:
        try:
            vk_notifier.send_notification(
                message=message,
                image_base64=image_base64,
                detections=detections,
            )
        except Exception as e:
            print(f"[VK Bot] ❌ Ошибка в send_violation_alert: {e}")
            traceback.print_exc()
    else:
        print("[VK Bot] ❌ vk_notifier = None! Уведомление не отправлено!")
