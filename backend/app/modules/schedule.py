import asyncio
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


def seconds_until(hour: int, minute: int) -> float:
    now = datetime.now()
    next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if next_run <= now:
        next_run += timedelta(days=1)
    return (next_run - now).total_seconds()


def next_run_at(hour: int, minute: int) -> str:
    now = datetime.now()
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target.isoformat(timespec="minutes")


async def run_daily(hour: int, minute: int, job) -> None:
    while True:
        delay = seconds_until(hour, minute)
        logger.info("Следующий запуск робота через %s сек. (в %02d:%02d)", int(delay), hour, minute)
        await asyncio.sleep(delay)
        try:
            logger.info("Плановый запуск робота")
            await job()
        except Exception:
            logger.exception("Ошибка планового запуска робота")


async def run_due(job, interval: int = 30) -> None:
    logger.info("Проверка сроков публикации каждые %s сек.", interval)
    while True:
        try:
            await job()
        except Exception:
            logger.exception("Ошибка проверки сроков публикации")
        await asyncio.sleep(interval)
