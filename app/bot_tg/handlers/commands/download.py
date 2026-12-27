"""
app/bot_tg/handlers/commands/download.py

/download will be here
"""

import logging

from telegram import InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from ...ui.keyboards import generate_login_premium_keyboard
from ...ui.text_formatter import get_not_logged_in_message

#

logger = logging.getLogger(__name__)


async def get_user_account(
    user_id: int,
) -> None:
    """
    Placeholder. Later this will check your DB/Redis for a logged-in
    account and return something like {"downloads_count": 100, "is_premium": True}.
    Returns None while there is no login system.
    """
    return None


async def download_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    """
    This is for a way user can see all his download history
    """
    user = update.effective_user
    message = update.effective_message

    if not user or not message:
        logger.error("Could not retrieve effective user, message from update.")
        return

    account = await get_user_account(user_id=user.id)

    # Not logged in (this is always the case for now)
    if account is None:
        await message.reply_text(
            text=get_not_logged_in_message(),
            do_quote=True,
            reply_markup=InlineKeyboardMarkup(generate_login_premium_keyboard()),
        )
        return
    # TODO
