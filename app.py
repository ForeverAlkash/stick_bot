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

# (Опционально) document id конкретного стикера-триггера: ответ этим стикером
# на медиа добавляет это медиа в стикерсет. Узнать id: ответь на стикер командой !айди
TRIGGER_STICKER_ID = os.getenv('TRIGGER_STICKER_ID', '')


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
    """Активация стикером: ответ конкретным стикером-триггером на медиа = добавить в стикерсет"""
    if not TRIGGER_STICKER_ID:
        return
    if not event.reply_to_msg_id or not event.sticker:
        return
    if event.sticker.id != int(TRIGGER_STICKER_ID):
        return

    logger.info(f'🎯 Активация стикером-триггером (id={event.sticker.id})')
    await run_add_sticker(event)


@client.on(events.NewMessage(from_users='me', pattern=r'!фото'))
async def handle_sticker_to_photo(event):
    """!фото в ответ на стикер — превращает его в GIF/фото"""
    from handlers.sticker_control import sticker_to_photo
    await sticker_to_photo(event, client)


@client.on(events.NewMessage(from_users='me', pattern=r'!айди'))
async def handle_sticker_id(event):
    """Показывает document id стикера, на который дан ответ"""
    if not event.reply_to_msg_id:
        error_msg = await event.reply('Ответь этой командой на стикер!')
        asyncio.create_task(delete_message_after(error_msg, 5))
        return

    replied_msg = await client.get_messages(event.chat_id, ids=event.reply_to_msg_id)
    doc = replied_msg.document if replied_msg and replied_msg.media else None

    if not doc:
        error_msg = await event.reply('В сообщении нет стикера/документа!')
        asyncio.create_task(delete_message_after(error_msg, 5))
        return

    await event.reply(f'Стикер id: {doc.id}')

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
