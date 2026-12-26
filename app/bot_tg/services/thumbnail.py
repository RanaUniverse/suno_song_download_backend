"""
app/bot_tg/thumbnail.py

This will decide what image will shows in the thumbnail for
the audio send to the user attached with this audio
"""

# app/bot_tg/services/thumbnail.py
from pathlib import Path

from app.config import BotConfig


def _brand_thumbnail(image_path: Path) -> Path | None:
    path = image_path
    return path if path.is_file() else None


def _song_thumbnail(audio_path: Path) -> Path | None:
    # Change this suffix if the saved cover image format ever changes.
    path = audio_path.with_suffix(".jpeg")
    return path if path.is_file() else None


def get_audio_thumbnail(
    cfg: BotConfig,
    audio_path: Path | None = None,
) -> Path | None:
    """
    Pick the thumbnail to send with an audio message.

    Modes (settings.bot.audio_thumbnail_mode):
      "none"  -> no thumbnail
      "brand" -> always the brand logo
      "song"  -> the song's own cover, falling back to the brand logo
                 (merged audio has no cover, so it also gets the logo)
    """

    mode = cfg.audio_thumbnail_mode

    if mode == "brand":
        return _brand_thumbnail(cfg.audio_thumbnail_brand_path)

    if mode == "song":
        if audio_path is not None:
            return _song_thumbnail(audio_path) or _brand_thumbnail(
                cfg.audio_thumbnail_brand_path
            )
        return _brand_thumbnail(cfg.audio_thumbnail_brand_path)

    return None
