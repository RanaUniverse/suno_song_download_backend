"""
app/bot_tg/handlers/song_link.py

Here songs link will extract from the message and then
the thigns will decide here what to do!
"""

import asyncio
import html
import logging
from pathlib import Path

from telegram import InlineKeyboardMarkup, Update
from telegram.constants import ChatAction
from telegram.error import BadRequest, TelegramError
from telegram.ext import ContextTypes

from app.config import AudioFormat, get_settings
from app.features.acemusic_downloader import AceSongScraper, DownloadedSong
from app.features.suno.models import SongInfo
from app.features.suno.service import download_suno_song
from app.features.suno_downloader import SunoScraper
from app.shared.song_info import calculate_song_cost

from ..constants import StickerFileId
from ..services.notifications import notify_song_downloaded
from ..services.thumbnail import get_audio_thumbnail
from ..ui.keyboards import generate_dynamic_keyboard
from ..ui.text_formatter import (
    generate_successful_song_caption,
    generate_wrong_suno_link_received_text,
)
from ..utils import get_cfg

#

logger = logging.getLogger(__name__)
settings = get_settings()


async def handle_suno_song_link(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    final_song_url: str,
    song_format: AudioFormat,
):
    """
    This function is called by another Update function there not directly
    general handler will call this if need
    """

    message = update.effective_message
    user = update.effective_user
    if not message or not user:
        logger.warning(
            "msg, user must present in call song link from message",
        )
        return
    cfg = get_cfg(context)
    fetch_task = asyncio.create_task(
        asyncio.to_thread(
            SunoScraper().scrape_song_info,
            final_song_url,
        )
    )

    lightning_sticker = await message.reply_sticker(
        StickerFileId.LIGHTNING,
    )

    try:
        song_data: SongInfo = await fetch_task

    except Exception as e:
        logger.error(f"Error scraping song: {e}")
        await lightning_sticker.delete()
        await message.reply_text(
            f"Timeout To Get The song\n" + generate_wrong_suno_link_received_text(),
            do_quote=True,
        )
        return

    logger.info(
        f"Basic Song Data Requested by, {user.id}:-> {song_data}",
    )

    star_cost = calculate_song_cost(
        song_info=song_data,
    )

    caption = generate_successful_song_caption(
        song_info=song_data,
        star_cost=star_cost,
    )

    # Here i need to check if user has valid star in his wallet
    # i will impliment these features later

    try:
        if cfg.send_song_photo:
            buttons = generate_dynamic_keyboard(context.bot.username, final_song_url)
            await message.reply_photo(
                photo=song_data.image_url or "",
                # TODO i need to think how to handle image if not
                caption=caption,
                do_quote=True,
                reply_markup=InlineKeyboardMarkup(buttons),
            )

        loading_sticker = await message.reply_sticker(
            StickerFileId.LOADING_ROUNDED,
        )
        await lightning_sticker.delete()

        song_path_after_download = await asyncio.to_thread(
            download_suno_song,
            song_data,
            song_format,
        )

        uploading_sticker = await message.reply_sticker(
            StickerFileId.UPLOADING_CLOUD,
        )

        await loading_sticker.delete()

        if song_path_after_download is not None:
            # TODO
            audio_path = Path(song_path_after_download)

            with open(song_path_after_download, "rb") as file:
                await message.reply_chat_action(
                    action=ChatAction.UPLOAD_VOICE,
                )
                try:
                    song_caption = None
                    if cfg.show_song_caption:
                        song_caption = (
                            f"🎵✨ Enjoy Your Song!\n\n"
                            f"🌐 {settings.app.WEBSITE_URL}\n"
                            f"📥 Download Any Suno Song Instantly!\n"
                            f"💡 For the Best Experience, Open Our Website in Google Chrome 🚀"
                        )
                    audio_after_send = await message.reply_audio(
                        audio=file,
                        duration=song_data.duration_in_seconds,
                        # filename="I will not pass because this is will generate automatically",
                        # performer="Rana Universe Performer",
                        # title="Rana Universe Track Title",
                        caption=song_caption,
                        thumbnail=get_audio_thumbnail(cfg, audio_path),
                        do_quote=True,
                    )

                    if audio_after_send.audio:

                        user_mention = (
                            f'<a href="tg://user?id={user.id}">'
                            f"{html.escape(user.full_name)}</a>"
                        )
                        await notify_song_downloaded(
                            bot=context.bot,
                            audio_file_id=audio_after_send.audio.file_id,
                            user_name=f"{user_mention}",
                            song=song_data,
                            chat_id=cfg.song_forward_group_id,
                            user_id=user.id,
                        )

                except Exception as e:
                    await message.reply_text(
                        f"Sending Audio Got TimeOUT, Please Contact Admin",
                    )
                    logger.info(f"{e}")
                    return ()

        else:
            # this parts means the song path is none, ie not exists
            await message.reply_text(
                "❌ <b>Audio Download Failed</b>\n\n"
                "😔 I couldn't download the audio for this song right now.\n\n"
                "🔄 <b>Please try again in a few moments.</b>\n"
                "💡 If the problem continues, you can contact the admins for help. 🆘",
                do_quote=True,
            )

        await uploading_sticker.delete()

    except BadRequest as e:
        logger.warning(
            f"❌ Telegram could not send the image: {e}",
        )

        await message.reply_text(
            "❌ <b>Couldn't Process This Song</b>\n\n"
            "It looks like this link is <b>invalid, unavailable, "
            "or no longer accessible</b>.\n\n"
            "🔗 Please send a valid <b>Suno song URL</b> and try again.\n\n"
            "🎵 <i>Send the song link again to continue.</i>",
            do_quote=True,
        )

    except TelegramError as e:
        logger.warning(
            f"❌ Telegram error while sending photo: {e}",
        )

        await message.reply_text(
            caption,
            do_quote=True,
        )


async def handle_acemusic_song_link(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    final_song_url: str,
):
    message = update.effective_message
    chat = update.effective_chat
    user = update.effective_user
    if not message or not chat or not user:
        logger.warning("msg,chat,user must present in call song link from message")
        return

    # start downloading in a worker thread, show the sticker meanwhile
    task = asyncio.create_task(
        asyncio.to_thread(
            AceSongScraper().download_song,
            final_song_url,
            "downloads/acemusic",
        )
    )
    sticker = await message.reply_sticker(StickerFileId.LIGHTNING)

    result: DownloadedSong | None = None
    try:
        try:
            result = await task
        except Exception as e:
            logger.error(f"Error downloading acemusic song: {e}")
            result = None

        if result is None:
            await message.reply_text(
                "❌ Could not download this song. Please check the link and try again.",
                do_quote=True,
            )
            return

        print(f"Downloaded song path: {result.audio_path}")
        logger.info(f"Acemusic Downloaded {chat.id}:-> {result.audio_path}")

        # send the file to the user
        with open(result.audio_path, "rb") as audio_file:
            await message.reply_audio(
                audio=audio_file,
                duration=result.details.duration_in_seconds,
                title=result.details.title,
                do_quote=True,
                thumbnail=get_audio_thumbnail(get_cfg(context)),
            )

    except TelegramError as e:
        logger.warning(f"Telegram error while sending acemusic song: {e}")
        await message.reply_text(
            "Sending the audio failed, please try again.", do_quote=True
        )

    finally:
        # always delete the sticker, success or failure
        try:
            await sticker.delete()
        except TelegramError:
            pass

        # always delete the downloaded files from disk
        if result is not None:
            result.audio_path.unlink(missing_ok=True)
            if result.cover_path:
                result.cover_path.unlink(missing_ok=True)
