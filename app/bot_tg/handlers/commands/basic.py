"""
app/bot_tg/basic_commands.py

This will handle some basic commands of the bot like
/settings /help and so on
"""

from telegram import Update
from telegram.ext import ContextTypes

from app.bot_tg.utils import get_cfg

from ...ui.text_formatter import (
    get_about_message,
    get_help_message,
    get_settings_message,
    get_token_message,
)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Provides help instructions for using the bot.
    """

    message = update.effective_message
    if not message:
        return

    cfg = get_cfg(context)

    await message.reply_text(
        get_help_message(
            cfg,
        )
    )


async def about_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Tells the user about the project and web app connection.
    """
    message = update.effective_message
    if not message:
        return

    cfg = get_cfg(context)
    about_text = get_about_message(cfg)
    await message.reply_text(about_text)


async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Placeholder for managing user settings.
    """
    message = update.effective_message
    if not message:
        return
    text = get_settings_message()
    await message.reply_text(text)


async def token_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Placeholder for managing account tokens linked to the web app.

    This has not made yet i keep for link web and tg
    """
    message = update.effective_message
    if not message:
        return
    text = get_token_message()
    await message.reply_text(text)


async def photo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    For Now this will send the thumbnail image of the brand
    which is attached with all the songs base image per bot
    """
    msg = update.effective_message

    if not msg:
        return
    cfg = get_cfg(context)
    brand_thumbnail_path = cfg.audio_thumbnail_brand_path
    await msg.reply_photo(
        brand_thumbnail_path,
        # photo="https://avatars.githubusercontent.com/u/142967497?v=4",
    )
