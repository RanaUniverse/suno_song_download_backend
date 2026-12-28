"""
app/bot_tg/services/notifications.py

Messages that a bot sends to its own admin chat
(new user, song downloaded, merge done, text-to-audio).

Nothing here reads `settings` or `bot_data`. The handler knows which bot
got the message, so it reads `cfg = get_cfg(context)` and passes down:

    chat_id      -> cfg.notification_chat_id
    max_preview  -> cfg.max_text_preview_for_audio_creating

`user_name` must already be safe HTML (for example a mention link built
with escaped text). The bot is expected to use ParseMode.HTML by default.
"""

import logging
from collections.abc import Awaitable, Callable
from textwrap import shorten

from telegram import Bot, LinkPreviewOptions, User
from telegram.error import TelegramError

from app.features.suno.models import SongInfo

from ..ui.text_formatter import generate_song_details_only
from ..utils import escape_html

#

logger = logging.getLogger(__name__)
ChatId = int | str


async def _deliver(
    send: Callable[[ChatId], Awaitable[object]],
    event: str,
    *,
    chat_id: ChatId | None,
) -> bool:
    """
    Run `send(chat_id)` and handle Telegram errors in one place.

    Returns True if the message was sent, otherwise False.
    """
    if not chat_id:
        logger.warning(f"Notification '{event}' skipped: no chat configured.")
        return False

    try:
        await send(chat_id)
        return True

    except TelegramError as e:
        logger.warning(f"Notification '{event}' failed: {type(e).__name__}: {e}")
        return False


async def notify_new_user(
    bot: Bot,
    user: User,
    *,
    chat_id: ChatId | None,
) -> bool:
    """
    Tell the admin chat that a new user started this bot.
    """
    safe_name = escape_html(user.full_name)
    username = f"@{escape_html(user.username)}" if user.username else "none"

    text = (
        "👤 <b>New User Started the Bot</b>\n\n"
        "👤 <b>Name:</b>\n"
        f'<a href="tg://user?id={user.id}">{safe_name}</a>\n'
        f"🆔 <b>User ID:</b> <code>{user.id}</code>\n"
        f"<b>Username:</b> {username}"
    )

    async def send(target: ChatId) -> None:
        await bot.send_message(
            chat_id=target,
            text=text,
            link_preview_options=LinkPreviewOptions(is_disabled=True),
        )

    return await _deliver(send, "new_user", chat_id=chat_id)


async def notify_song_downloaded(
    bot: Bot,
    audio_file_id: str,
    user_name: str,
    user_id: int,
    song: SongInfo,
    *,
    chat_id: ChatId | None,
) -> bool:
    """
    Send a copy of the downloaded song to the admin chat.

    audio_file_id is the Telegram file_id of the audio already sent to
    the user, so the file is not uploaded again.
    """
    caption = (
        f"🎵 <b>Song downloaded by:</b> {user_name} "
        f"<code>{user_id}</code>"
        "\n\n"
        f"{generate_song_details_only(song)}"
    )

    async def send(target: ChatId) -> None:
        await bot.send_audio(
            chat_id=target,
            audio=audio_file_id,
            caption=caption,
        )

    return await _deliver(send, "song_downloaded", chat_id=chat_id)


async def notify_song_merge_done(
    bot: Bot,
    audio_file_id: str,
    user_name: str,
    merged_count: int,
    *,
    user_id: int,
    chat_id: ChatId | None,
) -> bool:
    """
    Send the merged audio to the admin chat.
    """
    caption = (
        f"🎶 <b>Songs merged by:</b> {user_name}\n"
        f"<code>{user_id}</code>\n"
        f"<b>Number of songs:</b> {merged_count}"
    )

    async def send(target: ChatId) -> None:
        await bot.send_audio(
            chat_id=target,
            audio=audio_file_id,
            caption=caption,
        )

    return await _deliver(send, "merge_done", chat_id=chat_id)


async def notify_text_to_audio_generated(
    bot: Bot,
    audio_file_id: str,
    user_name: str,
    source_text: str,
    *,
    chat_id: ChatId | None,
    user_id: int,
    max_preview: int,
    voice_name: str | None = None,
) -> bool:
    """
    Send the generated voice to the admin chat, with a short text preview.

    max_preview must be 1 or more. Keep it well below 1024, which is
    Telegram's limit for a whole caption.
    """
    preview = escape_html(shorten(source_text, width=max_preview, placeholder="…"))
    voice_line = (
        f"🎙️ <b>Voice:</b> <code>{escape_html(voice_name)}</code>\n"
        if voice_name
        else ""
    )

    caption = (
        f"🗣️ <b>Text to audio by:</b> {user_name}\n"
        f"<code>{user_id}</code>\n"
        f"{voice_line}\n"
        f"📝 <b>Text:</b>\n<i>{preview}</i>"
    )

    async def send(target: ChatId) -> None:
        await bot.send_audio(chat_id=target, audio=audio_file_id, caption=caption)

    return await _deliver(send, "text_to_audio", chat_id=chat_id)
