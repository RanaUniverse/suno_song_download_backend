"""
app/bot_tg/registry.py

Here i will register all the handler to work with my
bot's application
"""

from ptb_multibot import register_admin
from ptb_multibot.types import BotApplication
from telegram.ext import CommandHandler, MessageHandler, filters

from app.bot_tg.handlers.audio import audio_handler
from app.bot_tg.handlers.commands.basic import (
    about_command,
    help_command,
    photo_command,
    settings_command,
    token_command,
)
from app.bot_tg.handlers.commands.download import download_command
from app.bot_tg.handlers.commands.start import start_command
from app.bot_tg.handlers.document import handle_document_file
from app.bot_tg.handlers.general import route_text_message
from app.bot_tg.handlers.photo import photo_handler
from app.bot_tg.handlers.video import get_video_file_id
from app.bot_tg.merge import merge_audio_conversation_handler


def register_all(app: BotApplication) -> None:
    """
    Called once for every bot, including cloned ones.
    """

    start_handler = CommandHandler("start", start_command)
    text_handler = MessageHandler(
        filters=filters.TEXT & (~filters.COMMAND) & filters.ChatType.PRIVATE,
        callback=route_text_message,
    )
    help_handler = CommandHandler("help", help_command)
    about_handler = CommandHandler("about", about_command)
    settings_handler = CommandHandler("settings", settings_command)
    token_handler = CommandHandler("token", token_command)
    photo_command_handler = CommandHandler("photo", photo_command)
    download_command_handler = CommandHandler("my_downloads", download_command)

    app.add_handler(merge_audio_conversation_handler)
    app.add_handler(start_handler)
    app.add_handler(text_handler)
    app.add_handler(help_handler)
    app.add_handler(about_handler)
    app.add_handler(settings_handler)
    app.add_handler(token_handler)
    app.add_handler(photo_command_handler)
    app.add_handler(download_command_handler)

    app.add_handler(
        MessageHandler(
            filters.PHOTO,
            photo_handler,
        )
    )
    app.add_handler(
        MessageHandler(
            filters.VIDEO,
            get_video_file_id,
        )
    )
    app.add_handler(
        MessageHandler(
            filters.AUDIO,
            audio_handler,
        )
    )
    app.add_handler(
        MessageHandler(
            filters.ATTACHMENT,
            handle_document_file,
        )
    )

    register_admin(app)
