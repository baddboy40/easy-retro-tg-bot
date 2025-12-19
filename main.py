"""Основной файл запуска бота"""
import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from config import settings
from database import db
from handlers import start, teams, retrospectives, cards

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    """Основная функция запуска бота"""
    # Инициализация базы данных
    logger.info("Инициализация базы данных...")
    await db.init_db()
    logger.info("База данных инициализирована")
    
    # Создание бота и диспетчера
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher(storage=MemoryStorage())
    
    # Регистрация роутеров
    # Важно: роутеры с обработчиками сообщений с FSM состояниями должны быть зарегистрированы первыми
    # чтобы они имели приоритет над общими обработчиками
    dp.include_router(cards.router)  # Должен быть первым для обработки сообщений с состоянием
    dp.include_router(teams.router)
    dp.include_router(retrospectives.router)
    dp.include_router(start.router)  # Команда /start должна быть последней
    
    logger.info("Бот запущен")
    
    # Запуск polling
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен")
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}", exc_info=True)

