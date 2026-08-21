import os
import sys
import asyncio
from telethon import TelegramClient
from telethon.tl.types import MessageMediaPhoto, MessageMediaDocument
from telethon.errors import FloodWaitError, UserDeactivatedBanError

# Исправление кодировки для Windows консоли
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')
    # Установка кодовой страницы консоли на UTF-8
    os.system('chcp 65001 >nul')

# Конфигурация API
api_id = 37537926
api_hash = '3f791ae40e4ddc745cf651bfef3c6e8f'
phone = '+77716315817'

# Создание клиента
client = TelegramClient('session_name', api_id, api_hash)

def normalize_channel_input(channel_input):
    """
    Преобразует ссылку Telegram в нормальный username.
    Например:
    https://t.me/channelname) -> @channelname
    t.me/channelname -> @channelname
    channelname -> @channelname
    """
    if not channel_input:
        return channel_input

    channel_input = channel_input.strip()
    if channel_input.startswith('https://') or channel_input.startswith('http://'):
        channel_input = channel_input.split('://', 1)[1]
    if channel_input.startswith('t.me/'):
        channel_input = channel_input.split('t.me/', 1)[1]
    if channel_input.startswith('@'):
        return channel_input
    return '@' + channel_input

async def check_account_status():
    """
    Проверяет статус аккаунта (авторизован ли, забанен ли).
    """
    try:
        await client.start(phone)
        print("Аккаунт авторизован и активен.")
        return True
    except UserDeactivatedBanError:
        print("Аккаунт забанен! Невозможно продолжить.")
        return False
    except FloodWaitError as e:
        print(f"Слишком много запросов. Подождите {e.seconds} секунд.")
        return False
    except Exception as e:
        print(f"Ошибка авторизации: {e}")
        return False

async def download_photo_from_message(message, photo_dir, semaphore):
    """Скачивает фото из одного сообщения в нужную папку."""
    async with semaphore:
        try:
            file_path = await client.download_media(message, photo_dir)
            return message.id, file_path, None
        except Exception as e:
            return message.id, None, str(e)

async def download_media_from_channel(channel_username, download_dir='downloads'):
    """
    Скачивает только фото из канала.
    Сортирует их в папку downloads/photos.
    """
    if not await check_account_status():
        return

    try:
        # Получение канала
        channel = await client.get_entity(channel_username)
    except ValueError as e:
        print(f"Канал '{channel_username}' не найден. Проверьте username (должен быть публичным, например @channelname).")
        return

    # Создание папки для фото
    photo_dir = os.path.join(download_dir, 'photos')
    os.makedirs(photo_dir, exist_ok=True)

    # Подготовка параллельной загрузки фото
    semaphore = asyncio.Semaphore(8)
    tasks = []
    photo_count = 0

    async for message in client.iter_messages(channel, limit=None):
        if not isinstance(message.media, MessageMediaPhoto):
            continue
        photo_count += 1
        tasks.append(asyncio.create_task(download_photo_from_message(message, photo_dir, semaphore)))

    if photo_count == 0:
        print("В канале нет фото для загрузки или доступ ограничен.")
        return

    downloaded_count = 0
    failed_count = 0

    for message_id, file_path, error in await asyncio.gather(*tasks, return_exceptions=False):
        if error:
            failed_count += 1
            print(f'Ошибка при загрузке фото из сообщения {message_id}: {error}')
        elif file_path:
            downloaded_count += 1
            print(f'Скачано фото: {file_path}')
        else:
            failed_count += 1
            print(f'Не удалось сохранить фото из сообщения {message_id}')

    print(f"Обработано фото-сообщений: {photo_count}, скачано файлов: {downloaded_count}, ошибок: {failed_count}")
    print("Все доступные фото скачаны.")

async def sort_and_display_messages(channel_username, sort_by='date'):
    """
    Сортирует и отображает материалы (сообщения) в канале.
    sort_by: 'date' или 'type'
    """
    if not await check_account_status():
        return

    try:
        channel = await client.get_entity(channel_username)
    except ValueError as e:
        print(f"Канал '{channel_username}' не найден. Проверьте username (должен быть публичным, например @channelname).")
        return

    messages = await client.get_messages(channel, limit=None)

    if sort_by == 'date':
        # Сортировка по дате (новые сначала)
        sorted_messages = sorted(messages, key=lambda m: m.date or 0, reverse=True)
    elif sort_by == 'type':
        # Сортировка по типу медиа
        def get_type(msg):
            if not msg.media:
                return 'text'
            if isinstance(msg.media, MessageMediaPhoto):
                return 'photo'
            if isinstance(msg.media, MessageMediaDocument):
                if msg.media.document.mime_type.startswith('video/'):
                    return 'video'
                return 'document'
            return 'other'
        sorted_messages = sorted(messages, key=get_type)
    else:
        sorted_messages = messages

    # Отображение
    for msg in sorted_messages:
        media_type = 'text'
        if msg.media:
            if isinstance(msg.media, MessageMediaPhoto):
                media_type = 'photo'
            elif isinstance(msg.media, MessageMediaDocument):
                if msg.media.document.mime_type.startswith('video/'):
                    media_type = 'video'
                else:
                    media_type = 'document'
        print(f"Дата: {msg.date}, Тип: {media_type}, Текст: {msg.text[:50] if msg.text else 'Нет текста'}")

if __name__ == '__main__':
    channel_input = input("Введите username или ссылку канала (например, @channelname или https://t.me/channelname): ")
    channel_username = normalize_channel_input(channel_input)
    action = input("Выберите действие: 1 - Скачать все медиа, 2 - Сортировать и отобразить сообщения: ")

    if action == '1':
        asyncio.run(download_media_from_channel(channel_username))
    elif action == '2':
        sort_option = input("Сортировать по: 1 - дате, 2 - типу: ")
        sort_by = 'date' if sort_option == '1' else 'type'
        asyncio.run(sort_and_display_messages(channel_username, sort_by))
    else:
        print("Неверный выбор.")