"""
app/web/lifespan.py

"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.shared.telegram_sender import build_sender_bot
from app.web.cleanup import periodic_cleanup
from app.web.notifier import Notifier

#

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    notify = settings.web_notify
    cfg = settings.config_for(notify.notifier_bot)
    token = settings.token_for(notify.notifier_bot)

    async with build_sender_bot(token, cfg.local_api) as bot:
        app.state.notifier = Notifier(lambda: bot, cfg, notify)
        cleanup_task = asyncio.create_task(periodic_cleanup())
        try:
            yield
        finally:
            cleanup_task.cancel()
            await app.state.notifier.drain()
