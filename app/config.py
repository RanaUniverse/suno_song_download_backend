"""
app/config.py

Here i will keep the config related things of different useful
private and useful data
"""

import html
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, TypeGuard
from urllib.parse import urlsplit


from pydantic import (  # AnyHttpUrl,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)

#

logger = logging.getLogger(__name__)
BotName = str
BotToken = str


NAME_RE = re.compile(r"[a-z0-9_]{1,32}")
TOKEN_PREFIX = "tokens_"  # lowercase: pydantic lowercases the .env keys


SUPPORTED_AUDIO_FORMAT = ("m4a", "mp3", "wav")
AudioFormat = Literal[
    "m4a",
    "mp3",
    "wav",
]
ThumbnailMode = Literal[
    "song",
    "brand",
    "none",
]


def _is_dict(value: object) -> TypeGuard[dict[str, Any]]:
    """True if value is a dict (our config dicts always have str keys)."""
    return isinstance(value, dict)


def _deep_merge(base: dict[str, Any], over: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in over.items():
        current = out.get(key)
        if _is_dict(value) and _is_dict(current):
            out[key] = _deep_merge(current, value)
        else:
            out[key] = value
    return out


class WebAppSettings(BaseModel):
    """
    Here i will keep flask/fastapi
    app related things to run
    """

    DEV_FRONTEND_PORTS: list[int] = Field(
        default=[3000, 5500],
        description="in locally the frontend app is running in any of those ports",
    )

    host: str = "0.0.0.0"
    port: int = Field(default=9999, ge=1, le=65535)
    debug: bool = False
    secret_key: SecretStr = Field(min_length=32)
    login_backend: Literal[
        "SQLMODEL",
        "MONGODB",
        "MEMORY",
    ]
    validation_mode: Literal[
        "DEVELOPMENT",
        "PRODUCTION",
    ] = "PRODUCTION"  # Only this two supports now

    WEBSITE_URL: str = "https://SunoAisongDownload.online"

    def url_for(self, path: str) -> str:
        """It will build the final url with the path keeping at last"""
        return f"{self.WEBSITE_URL.rstrip('/')}/{path.lstrip('/')}"

    @property
    def ALLOWED_ORIGINS(self) -> list[str]:
        if self.validation_mode == "DEVELOPMENT":
            return [
                f"http://{host}:{port}"
                for host in ("localhost", "127.0.0.1")
                for port in self.DEV_FRONTEND_PORTS
            ]

        url = urlsplit(self.WEBSITE_URL)
        domain = url.netloc.lower().removeprefix("www.")
        return [
            f"{url.scheme}://{domain}",
            f"{url.scheme}://www.{domain}",
        ]


class MailAddressSettings(BaseModel):
    """
    All the email address which need to be given
    in different case i will keep those here
    """

    # This from email should be match in the coresponding provider
    from_email_default: EmailStr | None = None  # TODO

    reply_to_default: EmailStr | None = Field(default=None, repr=False)


class MailSettings(BaseModel):
    """
    Email related configuraiton will be here
    username and password i will get to login
    and from email is my email id other will see
    """

    provider: Literal[
        "local",
        "smtp",
    ]
    # how i can say it value will only, "local" or "smtp"

    host: str
    port: int
    username: str
    password: SecretStr
    security: Literal[
        "ssl",
        "starttls",
    ]

    address: MailAddressSettings = Field(default_factory=MailAddressSettings)


class OTPSettings(BaseModel):

    backend: Literal[
        "local",
        "redis",
    ]


class RedisSettings(BaseModel):
    """
    Redis config will be here
    """

    host: str = "localhost"
    port: int = 6379
    db: int = 0

    username: str | None = None
    password: SecretStr | None = None

    # If provided, this takes priority over host,port,etc.
    url: str | None = None


class DatabaseSettings(BaseModel):
    """
    Database related maybe i will use postgres or sqlite
    so their configurations i will write here

    For Sqlite i will just use the default things.
    For Postgres i will use all the username, password,
    host, port, name should be given
    """

    backend: Literal[
        "sqlite",
        "postgres",
    ] = "sqlite"

    sqlite_filename: str = "local_database.db"

    username: str | None = None
    password: SecretStr | None = None
    host: str | None = None
    port: int | None = None
    name: str | None = None

    @property
    def db_url(self) -> str:
        if self.backend == "postgres":
            if (
                self.username is None
                or self.password is None
                or self.host is None
                or self.port is None
                or self.name is None
            ):
                raise RuntimeError(
                    f"For Postgresql the value of all DB "
                    "Connections this must be not None",
                )

            POSTGRES_URL = (
                f"postgresql+psycopg2://"
                f"{self.username}:"
                f"{self.password.get_secret_value()}@"
                f"{self.host}:"
                f"{self.port}/"
                f"{self.name}"
            )
            return POSTGRES_URL

        elif self.backend == "sqlite":
            sqlite_filepath = self.sqlite_filename
            SQLITE_URL = f"sqlite:///" f"{sqlite_filepath}"
            return SQLITE_URL

        else:
            raise RuntimeError(
                "Database should be sqlite or postgres for now",
            )


class LocalBotApiSettings(BaseModel):
    """
    Settings for the self-hosted Telegram Bot API server.
    When enabled=False the bot talks to api.telegram.org as normal.
    """

    enabled: bool = Field(
        default=False,
        description="Use my own local Bot API server instead of api.telegram.org",
    )

    server_url: str = Field(
        default="http://localhost:8081",
        description="Where the local Bot API server is reachable, no trailing slash. "
        "In Docker compose with two containers this becomes http://telegram-bot-api:8081",
    )

    local_mode: bool = Field(
        default=True,
        description="True only if the bot can read the same filesystem as the "
        "Bot API server (same machine, or a shared volume at the same path).",
    )


class SongSettings(BaseModel):
    duration_threshold_seconds: int = Field(
        default=180,
        description="Duration in seconds used to determine whether a song is short or long.",
    )

    short_cost: int = 2
    long_cost: int = 3

    cost_applicable: bool = Field(
        default=False,
        description="Whether downloading a song costs credits.",
    )

    download_automatic: bool = Field(
        default=True,
        description="Whether songs should be downloaded automatically.",
    )


class AudioMergeSettings(BaseModel):
    """Configuration for merging audio files in Telegram."""

    enabled: bool = Field(
        default=True,
        description="Whether audio merging is enabled.",
    )

    min_files: int = Field(
        default=2,
        ge=2,
        description="Minimum number of audio files required for merging.",
    )

    max_files: int = Field(
        default=20,
        ge=2,
        description="Maximum number of audio files allowed in one merge.",
    )

    work_dir: Path = Field(
        default=Path("downloads/merge_audio"),
        description="Directory used to store temporary merge files.",
    )

    inform_each_audio_received: bool = Field(
        default=True,
        description="it wil say if on merge songs case it will send the song "
        "details at first or not",
    )


class PathSettings(BaseModel):
    data_foldername: str = "data"
    log_filename: str = "LogFile.log"
    auto_download_dir: Path = Path("downloads/auto_download")


class ExternalSettings(BaseModel):
    suno_target_domain: str = "suno.com"

    razorpay_profile_link: str = "https://razorpay.me/@RanaUniverse"
    paypal_profile_link: str = "https://paypal.me/RanaUniverse321"
    my_donation_website: str = "https://donate.Rana49.online"
    suno_song_create_link: str = "https://suno.com/create"
    my_email_id: str = "RanaUniverse321+tg_bot_help@gmail.com"


class AceMusicSettings(BaseModel):
    base_urlL: str = "https://acemusic.ai"
    domains: tuple[str, ...] = ("acemusic.ai",)


class SunoSettings(BaseModel):
    base_url: str = "https://suno.com"

    home_urls: tuple[str, ...] = (
        "https://suno.com",
        "http://suno.com",
        "https://suno.ai",
        "http://suno.ai",
    )

    domains: tuple[str, ...] = (
        "suno.com",
        "suno.ai",
    )

    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    )
    accept: str = (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,*/*;q=0.8"
    )
    accept_language: str = "es-ES,es;q=0.9,en;q=0.8"

    @property
    def default_headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.user_agent,
            "Accept": self.accept,
            "Accept-Language": self.accept_language,
            "Referer": f"{self.base_url}/",
            "Origin": self.base_url,
        }

    @property
    def share_api_headers(self) -> dict[str, str]:
        """
        i will use this headers for resolve the url or id
        mainly form this website
        f"https://studio-api.prod.suno.com/api/share/code/{share_code}",
        """
        return {
            "User-Agent": self.user_agent,
            "Accept": "application/json, text/plain, */*",
            "Referer": f"{self.base_url}/",
            "Origin": self.base_url,
        }


class ChannelConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chat_id: int  # -100..., used by the bot
    username: str | None = None  # public channel, with or without @
    invite_link: str | None = None  # private channel
    title: str = "Our Channel"  # shown if there is no username

    @model_validator(mode="after")
    def check_link(self) -> "ChannelConfig":
        if self.username:
            self.username = self.username.removeprefix("@")
        if not (self.username or self.invite_link):
            raise ValueError("Channel needs a username or an invite_link")
        return self

    @property
    def url(self) -> str:
        if self.username:
            return f"https://t.me/{self.username}"
        return self.invite_link or ""

    @property
    def label(self) -> str:
        return f"@{self.username}" if self.username else self.title

    @property
    def html_link(self) -> str:
        return f'<a href="{html.escape(self.url)}">{html.escape(self.label)}</a>'


class BotConfig(BaseModel):
    """Settings of one bot. NO token here."""

    start_message: str | None = None
    help_message: str | None = None

    demo_image_file_id: str | None = None
    demo_video_file_id: str | None = None
    demo_logo_file_id: str | None = None

    intro_video_file_id: str | None = None
    intro_image_file_id: str | None = None

    help_account_username: str | None = None
    song_forward_group_id: int | None = None
    notification_group_id: int | None = song_forward_group_id # for now only

    updates_channel: ChannelConfig | None = None  # replaces channel_username
    require_channel_join: bool = False

    send_song_photo: bool = Field(
        default=True,
        description="It send the photo of the song",
    )
    default_song_format: AudioFormat = "m4a"
    instant_song_send: bool = True
    audio_thumbnail_mode: ThumbnailMode = Field(
        default="brand",
        description=(
            "Thumbnail mode for audio sent through Telegram: "
            "'song' uses the song's thumbnail, "
            "'brand' uses the bot's brand logo, "
            "'none' sends no custom thumbnail."
        ),
    )
    audio_thumbnail_brand_path: Path = Path(
        "static/RanaUniverseLogoForThumbnailTelegramBot.png"
    )
    audio_thumbnail_browser_path: Path = Path("static/BrowserLogoForThumbnail.jpg")
    show_song_caption: bool = Field(
        default=True,
        description="If i want to shows some informaiton with "
        "the song i will use htis else mostly for "
        "the primium bot i will not send any information",
    )

    max_tts_chars: int = 3000
    max_text_preview_for_audio_creating: int = 100

    local_api: LocalBotApiSettings = Field(default_factory=LocalBotApiSettings)


class BotNotifySettings(BaseModel):
    """Messages the Telegram bots send to the owner."""

    startup_notify_enabled: bool = True


class WebNotifySettings(BaseModel):
    """Alerts the website sends to Telegram."""

    notifier_bot: BotName = "main_bot"
    health_check_notify_enabled: bool = True
    health_check_notify_chat_id: int | None = None
    web_download_notify_enabled: bool = True


class Settings(BaseSettings):
    """
    db: DatabaseSettings = DatabaseSettings()
    I give this because when not any default values set for the db
    it will make the class instance and use this values there!
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        toml_file="bots.toml",  # new
        extra="allow",
        # This need so that extra bot token can be passed
    )

    owner_name: str
    owner_tg_user_id: int

    bot_defaults: BotConfig = Field(default_factory=BotConfig)
    bots: dict[BotName, BotConfig] = {}

    bot_notify: BotNotifySettings = Field(default_factory=BotNotifySettings)
    web_notify: WebNotifySettings = Field(default_factory=WebNotifySettings)

    song: SongSettings
    data_path: PathSettings = Field(default_factory=PathSettings)
    external: ExternalSettings

    app: WebAppSettings
    otp: OTPSettings
    redis: RedisSettings
    mail: MailSettings = Field(repr=False)
    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    audio_merge: AudioMergeSettings = Field(default_factory=AudioMergeSettings)
    suno: SunoSettings = Field(default_factory=SunoSettings)
    acemusic: AceMusicSettings = Field(default_factory=AceMusicSettings)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (
            init_settings,
            dotenv_settings,
            TomlConfigSettingsSource(settings_cls),
        )

    @field_validator("bots")
    @classmethod
    def check_toml_names(
        cls,
        v: dict[BotName, BotConfig],
    ) -> dict[BotName, BotConfig]:
        for name in v:
            if not NAME_RE.fullmatch(name):
                raise ValueError(f"Bad bot name in toml: {name!r}")
        return v

    @model_validator(mode="after")
    def check_env_and_toml(self) -> "Settings":
        """Warn when a bot in bots.toml has no token in .env."""
        tokens = self.env_tokens()
        for name in self.bots:
            if name not in tokens:
                logger.warning("Bot %r is in bots.toml but has no token in .env", name)
        return self

    @model_validator(mode="after")
    def warn_unknown(self) -> "Settings":
        """Warn about keys that look like typos."""
        for key in self.model_extra or {}:
            if not key.startswith(TOKEN_PREFIX):
                logger.warning("Unknown setting %r (typo?)", key)
        return self

    def env_tokens(self) -> dict[BotName, BotToken]:
        """
        tokens_support=... in .env  ->  {"support": "..."}
        """
        extra = self.model_extra or {}
        tokens: dict[BotName, BotToken] = {}
        for key, value in extra.items():
            if not key.startswith(TOKEN_PREFIX):
                continue
            name = key.removeprefix(TOKEN_PREFIX)
            if not NAME_RE.fullmatch(name):
                raise ValueError(f"Bad bot name in .env: {key!r}")
            tokens[name] = str(value)
        return tokens

    def config_for(self, name: BotName) -> BotConfig:
        """
        bot_defaults first, then only the values written in that bot's section.
        """
        override = (
            self.bots[name].model_dump(exclude_unset=True) if name in self.bots else {}
        )
        return BotConfig.model_validate(
            _deep_merge(self.bot_defaults.model_dump(), override)
        )

    def token_for(self, name: BotName) -> BotToken:
        try:
            exist_token = self.env_tokens()[name]
            return exist_token
        except KeyError:
            raise RuntimeError(
                f"No token for bot {name!r}: add tokens{name} = ... to .env file"
            ) from None


@lru_cache
def get_settings() -> Settings:
    """
    i will use this to get my values
    """
    return Settings()  # type: ignore


settings = get_settings()

if __name__ == "__main__":

    print("xxx")
    print(settings.db.db_url)
    print("yyy")
