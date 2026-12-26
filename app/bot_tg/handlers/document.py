"""
app/bot_tg/handlers/document.py

It will decide what happens when a documents will comes here
"""

from pathlib import Path

from telegram import Update
from telegram.ext import ContextTypes

from app.config import get_settings

#

settings = get_settings()


def get_auto_download_dir() -> Path:
    raw_dir = settings.data_path.auto_download_dir
    download_dir = (
        raw_dir if raw_dir.is_absolute() else (Path.cwd() / raw_dir).resolve()
    )
    download_dir.mkdir(parents=True, exist_ok=True)
    return download_dir


# Resolve the download directory relative to the project working directory.
DOWNLOAD_DIR = (Path.cwd() / "downloads" / "auto_download").resolve()
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)


async def handle_document_file(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    message = update.effective_message

    if message is None:
        return

    document = message.effective_attachment

    if document is None:
        await message.reply_text("Please send a file as a document.")
        return

    print("A Document comes here", document)

    try:
        download_dir = get_auto_download_dir()
        filename = Path(document.file_name or "no_name_file").name  # type: ignore
        destination = download_dir / filename

        new_file = await context.bot.get_file(document.file_id)  # type: ignore
        location = await new_file.download_to_drive(custom_path=destination)

        await message.reply_text(
            f"✅ File downloaded successfully!\n" f"📁 Location: {location}"
        )
    except Exception:
        await message.reply_text("❌ Download Fails")
