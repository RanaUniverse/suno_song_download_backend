"""
app/bot_tg/utils.py

Here i will write some code which will help to
get the correct things for differne purpose
"""

import html
from urllib.parse import urlparse

from telegram import MessageEntity
from telegram.ext import ContextTypes

from app.config import BotConfig, settings
from app.features.base import SongProvider

#


SUNO_TARGET_DOMAIN = settings.external.suno_target_domain


SUNO_DOMAINS = settings.suno.domains
ACE_MUSIC_DOMAINS = settings.acemusic.domains


def host_matches(host: str, domains: tuple[str, ...]) -> bool:
    """
    True if host is the domain itself or any subdomain of it.
    """

    return any(host == d or host.endswith(f".{d}") for d in domains)


def extract_valid_song_link_from_message_entities(
    urls_dict: dict[MessageEntity, str],
    target_domain: str = SUNO_TARGET_DOMAIN,
) -> tuple[SongProvider | None, str]:
    """
    If the song provider exists it will return the str=song_link
    if no song provider link found then only send NOne & wrong first link

    if it not match it will give me false, last_link user send in the text
    """

    # valid_url = None
    formatted_url = ""

    # last_url = ""

    print(urls_dict)

    for url_text in urls_dict.values():
        if url_text.startswith(("http://", "https://")):
            formatted_url = url_text
        else:
            formatted_url = "https://" + url_text

        # for _, url_text in urls_dict.items():
        #     if url_text.startswith(("http://", "https://")):
        #         formatted_url = url_text
        #     else:
        #         formatted_url = "https://" + url_text

        parsed_url = urlparse(formatted_url)
        host = parsed_url.hostname or ""
        host = host.lower()

        if host_matches(host, SUNO_DOMAINS):
            return (SongProvider(name="suno"), formatted_url)

        if host_matches(host, ACE_MUSIC_DOMAINS):
            return (SongProvider(name="acemusic"), formatted_url)

        # print("DDDDD")
        # print(domain)

        # if domain == SUNO_TARGET_DOMAIN or domain.endswith(f".{target_domain}"):
        #     valid_url = formatted_url
        #     break

    # if valid_url:
    #     return True, valid_url
    # else:
    #     return False, formatted_url
    return None, formatted_url


def escape_html(
    value: object | None,
) -> str:
    """
    Escape for Telegram HTML.
    None becomes an empty string.
    """
    return "" if value is None else html.escape(str(value))


def escape_html_or_default(
    value: object | None,
    default: str = "Not Provided By Telegram",
) -> str:
    """
    Escape, or return `default` if the value is None or empty.
    """
    if value is None or value == "":
        return default
    return html.escape(str(value))


def get_cfg(context: ContextTypes.DEFAULT_TYPE) -> BotConfig:
    cfg = context.bot_data.get("cfg")
    if not isinstance(cfg, BotConfig):
        raise RuntimeError(
            "bot_data['cfg'] is missing or has the wrong type",
        )
    return cfg
