"""
app/shared/telegram_sender.py

Here i will build the telegram bot object so that it will able to use
this for easy access in my fastapi places
"""

from telegram.constants import ParseMode
from telegram.ext import Defaults, ExtBot
from telegram.request import HTTPXRequest

from app.config import LocalBotApiSettings

#


def make_request() -> HTTPXRequest:
    return HTTPXRequest(
        connection_pool_size=10,
        connect_timeout=30,
        read_timeout=30,
        write_timeout=30,
        pool_timeout=30,
        media_write_timeout=120,
    )


def build_sender_bot(token: str, local_api: LocalBotApiSettings) -> ExtBot[None]:
    defaults = Defaults(parse_mode=ParseMode.HTML)
    request = make_request()

    if not local_api.enabled:
        # normal case: PTB's own default URLs (api.telegram.org)
        return ExtBot(
            token=token,
            defaults=defaults,
            request=request,
        )

    # below blcok will run when the local bot api is setup there
    base = local_api.server_url.rstrip("/")
    return ExtBot(
        token=token,
        base_url=f"{base}/bot",
        base_file_url=f"{base}/file/bot",
        local_mode=local_api.local_mode,
        defaults=defaults,
        request=request,
    )
