"""
app/features/suno/service.py

Basic suno related services will be here which will my main entrypoint
of this suno maybe i think like this

This will have mainly the song download function
"""

import logging

from app.config import AudioFormat
from app.features.suno.models import SongInfo
from app.features.suno_downloader import SunoScraper

#

logger = logging.getLogger(__name__)


def download_suno_song(
    info: SongInfo,
    # song_link: str,
    audio_format: AudioFormat,
    output_dir: str = "downloads",
) -> str | None:
    scraper = SunoScraper()

    try:
        result = scraper.download_song(
            info,
            output_dir=output_dir,
            audio_format=audio_format,
        )
        return result.audio_path

    except Exception:
        logger.exception("Suno Download Failed")
        return None
