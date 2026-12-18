from telethon import TelegramClient, events
import os
import asyncio
import logging
from dotenv import load_dotenv

# Load configuration from environment variables
load_dotenv()
API_ID = int(os.getenv('API_ID', 0))
API_HASH = os.getenv('API_HASH')
STICKERSET_NAME = os.getenv('STICKERSET_NAME', '')
STICKERSET_TITLE = os.getenv('STICKERSET_TITLE', '')

from config.config_handlers import logger, cleanup_temp_files, delete_message_after

# Optional: Telegram channel ID to forward stickers to (set in .env)
CHANNEL_ID = os.getenv('CHANNEL_ID')
if CHANNEL_ID:
    try:
        CHANNEL_ID = int(CHANNEL_ID)
    except ValueError:
        logger.warning(f'Invalid CHANNEL_ID value: {CHANNEL_ID}')
        CHANNEL_ID = None
else:
    CHANNEL_ID = None


client = TelegramClient('session', API_ID, API_HASH)

# (Опционально) короткое имя стикерпака-триггера: любой стикер из него,
# отправленный в ответ на медиа, добавляет это медиа в стикерсет
TRIGGER_STICKERSET = os.getenv('TRIGGER_STICKERSET', '')


def run_add_sticker(event):
    """Общий запуск добавления стикера из обработчиков"""
    from handlers.sticker_control import add_sticker_to_set
    return add_sticker_to_set(
        event, client,
        stickerset_name=STICKERSET_NAME,
        stickerset_title=STICKERSET_TITLE,
        channel_id=CHANNEL_ID
    )


@client.on(events.NewMessage(from_users='me', pattern=r'!спизжено'))
async def handle_sticker_command(event):
    """Обработчик команды !спизжено"""
    await run_add_sticker(event)


@client.on(events.NewMessage(from_users='me', outgoing=True))
async def handle_sticker_trigger(event):
    """Активация стикером: ответ стикером из пака-триггера на медиа = добавить в стикерсет"""
    if not TRIGGER_STICKERSET:
        return
    if not event.reply_to_msg_id or not event.sticker:
        return

    from telethon.tl.types import DocumentAttributeSticker

    doc = event.sticker
    if not doc:
        return

    for attr in doc.attributes:
        if isinstance(attr, DocumentAttributeSticker) and attr.stickerset:
            short_name = getattr(attr.stickerset, 'short_name', '')
            if short_name == TRIGGER_STICKERSET:
                logger.info(f'🎯 Активация стикером из пака {TRIGGER_STICKERSET}')
                await run_add_sticker(event)
            return

async def main():
    """Главная функция бота."""
    # Очистка временных файлов
    logger.info('🧹 Очистка старых временных файлов...')
    cleanup_temp_files()

    logger.info('Подключение к Telegram...')
    try:
        # Автоматическое соединение и аутентификация
        await client.start()
        me = await client.get_me()
        logger.info('✅ Клиент запущен и готов к работе!')
        logger.info(f'Пользователь: {me.first_name} ({me.id})')

        # Запуск прослушивания входящих сообщений
        await client.run_until_disconnected()
    except Exception as e:
        logger.error(f'Ошибка при запуске бота: {e}', exc_info=True)
        raise
    finally:
        if client.is_connected():
            await client.disconnect()
            logger.info('🔌 Клиент отключён.')

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info('Бот остановлен пользователем.')
    except Exception as e:
        logger.error(f'Критическая ошибка: {e}', exc_info=True)
