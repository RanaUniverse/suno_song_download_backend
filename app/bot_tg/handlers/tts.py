"""
app/bot_tg/handlers/tts.py

See here i will try to make how to handle the text to speech
"""

import html
import logging

from telegram import InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from app.config import get_settings
from app.features.tts.service import text_to_speech

from ..constants import StickerFileId
from ..services.notifications import notify_text_to_audio_generated
from ..services.thumbnail import get_audio_thumbnail
from ..ui.keyboards import generate_dynamic_keyboard
from ..utils import get_cfg

#

settings = get_settings()
logger = logging.getLogger(__name__)


async def handle_text_to_voice(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    text: str,
    max_tts_char: int,
):
    message = update.effective_message
    user = update.effective_user

    if not message or not user:
        logger.warning(
            "Message, user must present on handle text to voice",
        )
        return

    if len(text) > max_tts_char:
        await message.reply_text(
            f"Text too long (max {max_tts_char} characters) Use Premium Bot To Make Large 30 Minute Long Songs."
        )
        return

    # later i will check from other place what to use
    voice = (
        "bn-IN-TanishaaNeural" if has_bengali(text) else "en-IN-NeerjaExpressiveNeural"
    )

    wait_msg = await message.reply_text(
        "🎙 Generating Your Song, Please wait...",
        do_quote=True,
    )
    processing_sticker = await message.reply_sticker(StickerFileId.LIGHTNING)

    audio_path = None
    try:
        # updated_text = (
        #     text
        #     + "\n\n🍌 Advertise: You Can Also Create Unlimited Songs From: www.SunoAiSongDownload.Online"
        # )
        # i can do this from config for pro users or not
        updated_text = text
        audio_path = await text_to_speech(
            updated_text,
            user_id=user.id,
            voice=voice,
        )
        cfg = get_cfg(context)
        with open(audio_path, "rb") as f:
            buttons = generate_dynamic_keyboard(
                context.bot.username,
                settings.app.WEBSITE_URL,
            )
            send_audio = await message.reply_audio(
                reply_markup=InlineKeyboardMarkup(buttons),
                audio=f,
                do_quote=True,
                thumbnail=get_audio_thumbnail(cfg),
            )
            if send_audio:
                user_mention = (
                    f'<a href="tg://user?id={user.id}">'
                    f"{html.escape(user.full_name)}</a>"
                )
                await notify_text_to_audio_generated(
                    bot=context.bot,
                    audio_file_id=send_audio.audio.file_id,  # type: ignore
                    user_name=f"{user_mention}",
                    source_text=text,
                    user_id=user.id,
                    chat_id=cfg.song_forward_group_id,
                    max_preview=cfg.max_text_preview_for_audio_creating,
                )

    except Exception as e:
        logger.error(f"TTS failed for {user.id}: {e}")
        await message.reply_text(
            "❌ Couldn't generate the Song. Please try again or contact Admin."
        )

    finally:
        await wait_msg.delete()
        if audio_path:
            audio_path.unlink(missing_ok=True)

        await processing_sticker.delete()


def has_bengali(text: str) -> bool:
    return any("\u0980" <= ch <= "\u09ff" for ch in text)
