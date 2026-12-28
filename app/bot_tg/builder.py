"""
app/bot_tg/builder.py

Here i will build the different bot builder
"""

from ptb_multibot import (
    BotBuilder,
    BotManager,
    BotName,
    BotOptions,
    CoreSettings,
    LocalApi,
)
from telegram.request import HTTPXRequest

from app.config import get_settings

from .registry import register_all

#

settings = get_settings()


def options_for(name: BotName) -> BotOptions:
    print("options_for is called for:", name)
    cfg = settings.config_for(name)
    local_api = (
        LocalApi(cfg.local_api.server_url, cfg.local_api.local_mode)
        if cfg.local_api.enabled
        else None
    )
    return BotOptions(
        local_api=local_api,
        # notify_chat_id=settings.owner_tg_user_id,  # This says where startup messge will go
        extra=cfg,  # handlers read this from bot_data["cfg"]
    )


def configure_builder(name: str, builder: BotBuilder) -> BotBuilder:

    request = HTTPXRequest(
        connection_pool_size=50,
        connect_timeout=30,
        read_timeout=30,
        write_timeout=30,
        pool_timeout=30,
        media_write_timeout=300,
    )

    builder = builder.request(request)
    builder = builder.concurrent_updates(True)
    return builder


core = CoreSettings(
    owner_id=settings.owner_tg_user_id,
    owner_name=settings.owner_name,
    register=register_all,
    notify_enabled=settings.bot_notify.startup_notify_enabled,
    env_tokens=settings.env_tokens(),
    configure_builder=configure_builder,
    options_for=options_for,
)


def build_manager() -> BotManager:
    return BotManager(
        core,
    )
