"""
app/bot_tg/handlers/general.py

Some general things of handler will be here
"""

"""
app/bot_tg/handlers/song_link.py

Here songs link will extract from the message and then
the thigns will decide here what to do!
"""
import logging

from telegram import MessageEntity, Update  # LinkPreviewOptions,
from telegram.ext import ContextTypes

from ..constants import StickerFileId
from ..ui.text_formatter import (
    generate_no_link_received_text,
    generate_non_suno_link_received_text,
)
from ..utils import extract_valid_song_link_from_message_entities, get_cfg
from .song_link import handle_acemusic_song_link, handle_suno_song_link
from .tts import handle_text_to_voice

#

logger = logging.getLogger(__name__)


async def route_text_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    """
    This will take the message text and decide what to do
    """

    message = update.effective_message
    user = update.effective_user

    if not message or not user:
        logger.warning(
            "Message & User should present when in text",
        )
        return

    # https://docs.python-telegram-bot.org/en/stable/telegram.message.html#telegram.Message.parse_entities
    urls_dict = message.parse_entities(
        types=[
            MessageEntity.URL,
        ]
    )

    # print(f"Printing the URLS LIST {urls_dict}")

    if not urls_dict:
        cfg = get_cfg(context)
        text = generate_no_link_received_text()
        await message.reply_sticker(
            StickerFileId.NO_RED_SMOKE,
        )
        await message.reply_text(
            text,
        )
        await handle_text_to_voice(
            update=update,
            context=context,
            text=message.text or "No Text Found",
            max_tts_char=cfg.max_tts_chars,
        )

        return

    song_provider, final_url = extract_valid_song_link_from_message_entities(
        urls_dict,
    )

    if not song_provider:
        txt = generate_non_suno_link_received_text(
            wrong_url=final_url,
        )
        await message.reply_text(txt)
        return

    if song_provider.name == "suno":
        cfg = get_cfg(context)

        await handle_suno_song_link(
            update=update,
            context=context,
            final_song_url=final_url,
            song_format=cfg.default_song_format,
        )

    elif song_provider.name == "acemusic":

        await handle_acemusic_song_link(
            update,
            context,
            final_url,
        )
