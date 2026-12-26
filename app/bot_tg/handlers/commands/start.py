"""
app/bot_tg/start_handler.py

This will mainly defines what the start reply need to give to
the user when user start htis the logic will be here
"""

import logging

from telegram import InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from app.bot_tg.utils import get_cfg

from ...services.notifications import notify_new_user
from ...ui.keyboards import generate_dynamic_keyboard
from ...ui.text_formatter import (
    get_start_message,
    get_telegram_verification_failed_message,
    get_telegram_verification_success_message,
)

#

logger = logging.getLogger(__name__)


def verify_user_with_payload_value(
    payload: str,
    user_id: int,
) -> bool:
    """
    i will use this for different type of refer by another user

    For now as user_id is in the payload i will check this easily
    later i will add redis and so on for use this goodly
    """
    if payload == f"web_app_from_{user_id}":
        return True
    else:
        return False


async def start_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    user = update.effective_user
    message = update.effective_message

    if not user or not message:
        logger.error(
            "Could not retrieve effective user , message from update.",
        )
        return

    cfg = get_cfg(context)

    payload = context.args[0] if context.args else None

    if payload:
        verified = verify_user_with_payload_value(
            payload=payload,
            user_id=user.id,
        )
        if verified:
            txt = get_telegram_verification_success_message()
        else:
            txt = get_telegram_verification_failed_message()

        await message.reply_text(text=txt)
        return

    txt = get_start_message(
        cfg=cfg,
        full_name=user.full_name,
    )

    buttons = generate_dynamic_keyboard(context.bot.username)
    reply_markup = InlineKeyboardMarkup(buttons)

    if cfg.intro_video_file_id:
        await message.reply_video(
            video=cfg.intro_video_file_id,
            caption=txt,
            do_quote=True,
            reply_markup=reply_markup,
            show_caption_above_media=True,
        )
    else:
        await message.reply_text(
            text=txt,
            do_quote=True,
            reply_markup=reply_markup,
        )

    # now always on each /start it send as if new user
    # has came, but here is no way to check if htis isirst
    # time or not later i will do this #TODO
    await notify_new_user(
        bot=context.bot,
        user=user,
        chat_id=cfg.song_forward_group_id,
    )
