"""
app/features/acemusic_downloader.py

Scrape an AceMusic song page ONCE, then download the audio (and cover)
from the details we already have. No second scrape.

Typical use:

    scraper = AceSongScraper()
    details = scraper.fetch_song_details(url)          # 1 network call (page)
    audio = scraper.download_audio(details, folder)    # 1 network call (mp3)
    cover = scraper.download_cover(details, folder)    # 1 network call (jpg)

or, all in one:

    result = scraper.download_song(url, folder)
"""

import re
import uuid


from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup, Tag

from app.shared.logger_related import RanaLogger

#

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:130.0) Gecko/20100101 Firefox/130.0"
    ),
    "Referer": "https://acemusic.ai/",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


PAGE_TIMEOUT = 15  # seconds, for the HTML page
FILE_TIMEOUT = (10, 60)  # (connect, read) seconds, for mp3 / image files
CHUNK_SIZE = 64 * 1024 *1024

# Some servers send mp3 as octet-stream, so accept that too.
AUDIO_CONTENT_TYPES = ("audio/", "application/octet-stream")
IMAGE_CONTENT_TYPES = ("image/",)


def sanitize_filename(name: str, fallback: str = "acemusic_song") -> str:
    """
    Remove characters that are not allowed in file names.
    """
    clean = re.sub(r'[\\/*?:"<>|]', "", name)
    clean = clean.replace("\n", " ").replace("\r", "").strip()
    return clean[:90] if clean else fallback


def duration_to_seconds(duration: str | None) -> int | None:
    """
    "3:05" -> 185, "1:02:03" -> 3723, bad input -> None.
    Useful for Telegram's reply_audio(duration=...).
    """
    if not duration:
        return None
    try:
        total = 0
        for part in duration.split(":"):
            total = total * 60 + int(part)
        return total
    except ValueError:
        return None


# --------------------------------------------------------------------------
# Data models
# --------------------------------------------------------------------------


@dataclass
class LyricSection:
    """One section of the lyrics: intro, verse, chorus..."""

    heading: str
    content: str


@dataclass
class SongMetadata:
    author: str | None = None
    duration: str | None = None  # as shown on the page, e.g. "3:05"
    date: str | None = None


@dataclass
class AceSongDetails:
    title: str | None = None
    audio_url: str | None = None
    cover_url: str | None = None
    metadata: SongMetadata = field(default_factory=SongMetadata)
    lyrics: list[LyricSection] = field(default_factory=list)

    @property
    def duration_in_seconds(self) -> int | None:
        return duration_to_seconds(self.metadata.duration)


@dataclass
class DownloadedSong:
    """
    Result of download_song(): the details plus the files on disk.
    """

    details: AceSongDetails
    audio_path: Path
    cover_path: Path | None = None


# --------------------------------------------------------------------------
# HTML parsing helpers (pure functions, no network, easy to test)
# --------------------------------------------------------------------------


def _meta_content(
    soup: BeautifulSoup,
    prop: str,
) -> str | None:
    tag = soup.find("meta", property=prop)
    if isinstance(tag, Tag):
        value = tag.get("content")
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _parse_title(
    soup: BeautifulSoup,
) -> str:
    h1 = soup.select_one("main.song-page div.sp-title h1")
    if h1:
        return h1.get_text(strip=True)
    return _meta_content(soup, "og:title") or "Unknown Title"


def _parse_metadata(
    soup: BeautifulSoup,
) -> SongMetadata:
    meta = SongMetadata()

    meta_tag = soup.select_one("p.sp-meta")
    if not meta_tag:
        return meta

    when_tag = meta_tag.select_one("span.sp-when")
    if when_tag:
        when_text = when_tag.get_text(strip=True)

        # " · 3:05 · Nov 15, 2026"  ->  ["3:05", "Nov 15, 2026"]
        parts = [p.strip() for p in when_text.split("·") if p.strip()]
        if len(parts) >= 1:
            meta.duration = parts[0]
        if len(parts) >= 2:
            meta.date = parts[1]

        # The author is the rest of the text once the "when" part is removed.
        full_text = meta_tag.get_text(strip=True)
        meta.author = full_text.replace(when_text, "").strip() or None
    else:
        meta.author = meta_tag.get_text(strip=True) or None

    return meta


def _parse_lyrics(soup: BeautifulSoup) -> list[LyricSection]:
    sections: list[LyricSection] = []

    lyrics_section = soup.find("section", class_="sp-lyrics")
    if not isinstance(lyrics_section, Tag):
        return sections

    for sec in lyrics_section.find_all("div", class_="sp-sec"):
        h3 = sec.find("h3")
        p = sec.find("p")

        heading = h3.get_text(strip=True) if h3 else "Section"
        content = ""
        if isinstance(p, Tag):
            for br in p.find_all("br"):
                br.replace_with("\n")
            content = p.get_text()

        sections.append(LyricSection(heading=heading, content=content))

    return sections


def _extension_from_url(url: str, default: str) -> str:
    """
    Take the extension from the URL path only (the ?v=123 part is ignored).
    """
    suffix = Path(urlparse(url).path).suffix.lower()
    return (
        suffix
        if suffix in {".mp3", ".wav", ".m4a", ".jpg", ".jpeg", ".png", ".webp"}
        else default
    )


# --------------------------------------------------------------------------
# Scraper / downloader
# --------------------------------------------------------------------------


class AceSongScraper:
    def __init__(self, session: requests.Session | None = None):
        self.session = session or requests.Session()
        self.session.headers.update(HEADERS)

    # ---- 1. scrape -------------------------------------------------------

    def fetch_song_details(
        self,
        song_url: str,
    ) -> AceSongDetails | None:
        """
        Scrape title, audio url, cover url, metadata and lyrics from the page.
        Call this ONCE per song and pass the result to the download methods.
        """
        try:
            response = self.session.get(song_url, timeout=PAGE_TIMEOUT)
            response.raise_for_status()
        except requests.RequestException as e:
            RanaLogger.warning(f"AceMusic page request failed for {song_url}: {e}")
            return None

        soup = BeautifulSoup(
            response.text,
            "html.parser",
        )

        details = AceSongDetails(
            title=_parse_title(soup),
            audio_url=_meta_content(soup, "og:audio"),
            cover_url=_meta_content(soup, "og:image"),
            metadata=_parse_metadata(soup),
            lyrics=_parse_lyrics(soup),
        )

        if not details.audio_url:
            RanaLogger.warning(f"No og:audio found on {song_url}")
            return None

        return details

    # ---- 2. download (no scraping inside) --------------------------------

    def _download_audio(
        self,
        song: AceSongDetails,
        destination_folder: str | Path,
    ) -> Path | None:
        """
        Download the mp3 using the audio_url we already scraped.
        """
        if not song.audio_url:
            RanaLogger.warning("download_audio: song has no audio_url")
            return None

        ext = _extension_from_url(song.audio_url, default=".mp3")
        name = sanitize_filename(song.title or "")
        # short random suffix so two users downloading the same title never clash
        destination = Path(destination_folder) / f"{name}_{uuid.uuid4().hex[:8]}{ext}"

        return self._download_file(song.audio_url, destination, AUDIO_CONTENT_TYPES)

    def download_cover(
        self,
        song: AceSongDetails,
        destination_folder: str | Path,
    ) -> Path | None:
        """
        Download the cover image using the cover_url we already scraped.
        """
        if not song.cover_url:
            RanaLogger.warning("download_cover: song has no cover_url")
            return None

        ext = _extension_from_url(song.cover_url, default=".jpg")
        destination = Path(destination_folder) / f"{uuid.uuid4().hex}{ext}"

        return self._download_file(song.cover_url, destination, IMAGE_CONTENT_TYPES)

    # ---- 3. convenience: scrape + download -------------------------------

    def download_song(
        self,
        song_url: str,
        destination_folder: str | Path,
        with_cover: bool = True,
    ) -> DownloadedSong | None:
        """
        Scrape once, then download the audio (and optionally the cover).
        Returns None if the page or the audio could not be fetched.
        """
        details = self.fetch_song_details(song_url)
        if not details:
            return None

        audio_path = self._download_audio(details, destination_folder)
        if not audio_path:
            return None

        cover_path = (
            self.download_cover(details, destination_folder) if with_cover else None
        )

        return DownloadedSong(
            details=details,
            audio_path=audio_path,
            cover_path=cover_path,
        )

    # ---- internal --------------------------------------------------------

    def _download_file(
        self,
        url: str,
        destination: Path,
        allowed_content_types: tuple[str, ...],
    ) -> Path | None:
        """
        Stream a file to disk.

        - streams in chunks, so a big mp3 is never fully in memory
        - writes to "<name>.part" first and renames at the end, so a half
          downloaded file is never mistaken for a finished one
        - checks Content-Type so an HTML error page is not saved as mp3
        """
        destination.parent.mkdir(parents=True, exist_ok=True)
        part = destination.with_name(destination.name + ".part")

        try:
            with self.session.get(url, stream=True, timeout=FILE_TIMEOUT) as response:
                response.raise_for_status()

                content_type = response.headers.get("Content-Type", "").lower()
                if not content_type.startswith(allowed_content_types):
                    RanaLogger.error(
                        f"Unexpected Content-Type {content_type or 'unknown'!r} for {url}"
                    )
                    return None

                with part.open("wb") as f:
                    for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                        if chunk:
                            f.write(chunk)

            if part.stat().st_size == 0:
                RanaLogger.error(f"Downloaded an empty file from {url}")
                return None

            part.replace(destination)
            return destination

        except (requests.RequestException, OSError) as e:
            RanaLogger.error(f"Download failed for {url}: {e}")
            return None

        finally:
            # after a successful replace() the .part file is already gone
            part.unlink(missing_ok=True)


if __name__ == "__main__":
    scraper = AceSongScraper()
    result = scraper.download_song(
        "https://acemusic.ai/song/w3s99kc9npbs",
        destination_folder="downloads",
    )
    print(result)
