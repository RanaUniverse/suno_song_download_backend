"""
app/web/notifier.py

Telegram alerts for the website: visits and song downloads.

How it fits together
--------------------
1. The FastAPI `lifespan` builds ONE bot and ONE `Notifier` and keeps the
   notifier in `app.state.notifier`.
2. A route calls an event method (`visit`, `download_requested`, ...).
   The method returns at once.
3. The Telegram call runs later, in a background task. If it fails, the
   error is logged. It is never raised into the route.

Call the event methods only from `async def` routes: they need a running
event loop.
"""

import asyncio
import html
import ipaddress
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any, Final, cast
from zoneinfo import ZoneInfo

from fastapi import Request
from pydantic import BaseModel
from telegram import Bot
from telegram.error import BadRequest, Forbidden, RetryAfter, TelegramError

from app.config import BotConfig, WebNotifySettings

#

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")
BASE_DIR = Path(__file__).resolve().parents[2]  # <repo>/app/web/notifier.py -> <repo>

MAX_UPLOAD_BYTES: Final = 49 * 1024 * 1024  # api.telegram.org allows 50 MB
MAX_UPLOAD_BYTES_LOCAL: Final = 1990 * 1024 * 1024  # local Bot API server: 2000 MB
MAX_PENDING_ALERTS: Final = 100  # more waiting than this = Telegram is stuck

type BotGetter = Callable[[], Bot | None]
type Job = Callable[[], Awaitable[None]]


# ----------------------------------------------------------------------
# Data
# ----------------------------------------------------------------------


class ClientInfo(BaseModel):
    ip: str
    ipv4: str | None = None
    ipv6: str | None = None
    cf_ip: str | None = None
    country: str | None = None
    user_agent: str | None = None
    origin: str | None = None
    referer: str | None = None
    platform: str | None = None
    screen: str | None = None
    viewport: str | None = None
    lang: str | None = None
    tz: str | None = None


class HealthLog(ClientInfo):
    """A visit: who (ClientInfo) plus what they requested."""

    time: int
    method: str
    path: str
    query: str = ""
    dpr: str | None = None


# ----------------------------------------------------------------------
# Pure helpers: no Telegram, no network, easy to test
# ----------------------------------------------------------------------


def _valid_ip(value: object, version: int) -> str | None:
    """Accept only a real IP address of the given version."""
    if not isinstance(value, str):
        return None
    try:
        addr = ipaddress.ip_address(value[:45].strip())
    except ValueError:
        return None
    return str(addr) if addr.version == version else None


def _cloudflare_ip(request: Request, visitor_ip: str) -> str | None:
    peer = request.client.host if request.client else None
    if not peer or peer == visitor_ip or "cf-connecting-ip" not in request.headers:
        return None
    try:
        return peer if ipaddress.ip_address(peer).is_global else None
    except ValueError:
        return None


def _ip_lines(c: ClientInfo) -> str:
    return (
        f"📍 <b>IP used:</b> <code>{html.escape(c.ip)}</code>\n"
        f"4️⃣ <b>IPv4:</b> <code>{esc(c.ipv4)}</code>\n"
        f"6️⃣ <b>IPv6:</b> <code>{esc(c.ipv6)}</code>\n"
        f"☁️ <b>Cloudflare:</b> <code>{esc(c.cf_ip)}</code>\n"
    )


def esc(value: str | None) -> str:
    """
    HTML-escape a value for Telegram, '-' when empty.
    """
    return html.escape(value or "-")


def _cut(value: object, limit: int) -> str | None:
    """
    Make untrusted input safe: only strings, limited length, one line.
    (A visitor could send a number, a list, or text with line breaks.)
    """
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value[:limit].split())
    return cleaned or None


def _now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %I:%M:%S %p IST")


def get_client_ip(request: Request) -> str:
    """
    WARNING: any visitor can fake these headers. They are only trustworthy
    when EVERY request really comes through Cloudflare / your own proxy.
    """
    h = request.headers
    return (
        h.get("cf-connecting-ip")  # set by Cloudflare (real visitor)
        or h.get("x-forwarded-for", "").split(",")[0].strip()
        or h.get("x-real-ip")
        or (request.client.host if request.client else "unknown")
    )


def collect_client_info(
    request: Request,
    extras: dict[str, Any] | None = None,
) -> ClientInfo:
    """
    Headers come from the request; screen/lang/tz are sent by app.js in the body.
    """
    extras = extras or {}
    headers = request.headers
    ip = _cut(get_client_ip(request), 45) or "unknown"
    return ClientInfo(
        ip=ip,
        country=_cut(headers.get("cf-ipcountry"), 2),
        # the server-seen address wins over what the browser claims
        ipv4=_valid_ip(ip, 4) or _valid_ip(extras.get("ipv4"), 4),
        ipv6=_valid_ip(ip, 6) or _valid_ip(extras.get("ipv6"), 6),
        cf_ip=_cloudflare_ip(request, ip),
        user_agent=_cut(headers.get("user-agent"), 200),
        origin=_cut(headers.get("origin"), 100),
        referer=_cut(headers.get("referer"), 100),
        platform=_cut((headers.get("sec-ch-ua-platform") or "").strip('"'), 40),
        screen=_cut(extras.get("screen"), 20),
        viewport=_cut(extras.get("viewport"), 20),
        lang=_cut(extras.get("lang"), 20),
        tz=_cut(extras.get("tz"), 40),
    )


def _client_lines(c: ClientInfo) -> str:
    return (
        f"{_ip_lines(c)}"  # in _client_lines use _ip_lines(c)
        f"📱 <b>Platform:</b> {esc(c.platform)}\n"
        f"🖥 <b>Screen:</b> {esc(c.screen)} (window {esc(c.viewport)})\n"
        f"🌍 <b>Language / Timezone:</b> {esc(c.lang)} / {esc(c.tz)}\n"
        f"🔗 <b>Origin:</b> {esc(c.origin)}\n"
        f"💻 <b>Browser:</b> {esc(c.user_agent)}"
    )


def build_visit_text(log: HealthLog) -> str:
    when = datetime.fromtimestamp(log.time, tz=IST)
    full_path = f"{log.path}?{log.query}" if log.query else log.path
    return (
        "🌐 <b>Website Health Check Visit</b>\n\n"
        f"🕒 <code>{when:%Y-%m-%d %I:%M:%S %p} IST</code>\n"
        f"{_ip_lines(log)}"
        f"🏳️ <b>Country:</b> {esc(log.country)}\n"
        f"🔗 <b>Origin:</b> {esc(log.origin)}\n"
        f"↩️ <b>Referer:</b> {esc(log.referer)}\n"
        f"🛣 <b>Request:</b> <code>{html.escape(log.method)} "
        f"{html.escape(full_path[:200])}</code>\n"
        f"📱 <b>Platform:</b> {esc(log.platform)}\n\n"
        f"🖥 <b>Screen:</b> {esc(log.screen)} "
        f"(window {esc(log.viewport)}, ×{esc(log.dpr)})\n\n"
        f"🌍 <b>Language / Timezone:</b> {esc(log.lang)} / {esc(log.tz)}\n\n"
        f"💻 <b>Browser:</b> <code>{esc(log.user_agent)}</code>"
    )


def build_download_requested_text(client: ClientInfo, url: str, fmt: str) -> str:
    return (
        "🎧 <b>Song download requested</b>\n\n"
        f"🕒 <code>{_now_ist()}</code>\n"
        f"🔗 <b>Song URL:</b> {html.escape(url[:300])}\n"
        f"🎚 <b>Format:</b> {html.escape(fmt.upper())}\n"
        f"🏳️ <b>Country:</b> {esc(client.country)}\n"
        f"{_client_lines(client)}"
    )


def build_download_failed_text(client: ClientInfo, url: str, error: str) -> str:
    return (
        "❌ <b>Song download failed</b>\n\n"
        f"🔗 <code>{html.escape(url[:300])}</code>\n"
        f"📍 IP: <code>{html.escape(client.ip)}</code>\n"
        f"⚠️ {html.escape(error[:300])}"
    )


def build_song_caption(
    client: ClientInfo,
    *,
    url: str,
    title: str,
    fmt: str,
    duration_text: str,
) -> str:
    return (
        f"🎵 <b>{html.escape((title or 'Unknown')[:100])}</b>\n"
        f"🎚 {html.escape(fmt.upper())} • ⏱ {html.escape(duration_text)}\n"
        f"🔗 <code>{html.escape(url[:200])}</code>\n\n"
        "⬇️ <b>Downloaded from the website</b>\n"
        f"📍 IP: <code>{html.escape(client.ip)}</code>\n"
        f"📱 {esc(client.platform)} • 🖥 {esc(client.screen)} • 🌍 {esc(client.tz)}"
    )


# ----------------------------------------------------------------------
# The notifier
# ----------------------------------------------------------------------


class Notifier:
    """
    Sends website alerts to Telegram.

    It does not know how the bot was built. It is given a function that
    returns the bot (or None), plus the config it needs.
    """

    def __init__(
        self,
        get_bot: BotGetter,
        cfg: BotConfig,
        notify: WebNotifySettings,
    ) -> None:
        self._get_bot = get_bot
        self._cfg = cfg
        self._notify = notify
        self._tasks: set[asyncio.Task[None]] = set()

    # ---------- events: call these from your routes ----------

    def visit(self, log: HealthLog) -> None:
        if not self._notify.health_check_notify_enabled:
            return
        self._spawn(
            "visit alert",
            lambda: self._send_text(self._alert_chat_id, build_visit_text(log)),
        )

    def download_requested(self, client: ClientInfo, url: str, fmt: str) -> None:
        if not self._notify.web_download_notify_enabled:
            return
        self._spawn(
            "download-requested alert",
            lambda: self._send_text(
                self._alert_chat_id,
                build_download_requested_text(client, url, fmt),
            ),
        )

    def download_failed(self, client: ClientInfo, url: str, error: str) -> None:
        if not self._notify.web_download_notify_enabled:
            return
        self._spawn(
            "download-failed alert",
            lambda: self._send_text(
                self._alert_chat_id,
                build_download_failed_text(client, url, error),
            ),
        )

    def song_downloaded(
        self,
        client: ClientInfo,
        *,
        url: str,
        audio_path: Path,
        title: str,
        fmt: str,
        duration_text: str,
        duration_seconds: int,
    ) -> None:
        group_id = self._cfg.song_forward_group_id
        if not (self._notify.web_download_notify_enabled and group_id):
            return
        self._spawn(
            "song forward",
            lambda: self._forward_song(
                group_id,
                client,
                url=url,
                audio_path=audio_path,
                title=title,
                fmt=fmt,
                duration_text=duration_text,
                duration_seconds=duration_seconds,
            ),
        )

    # ---------- lifecycle ----------

    async def drain(self, timeout: float = 15.0) -> None:
        """Wait a little for pending alerts, then cancel the rest. Call on shutdown."""
        if not self._tasks:
            return
        _, pending = await asyncio.wait(set(self._tasks), timeout=timeout)
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    # ---------- internals ----------

    @property
    def _alert_chat_id(self) -> int | None:
        return self._notify.health_check_notify_chat_id

    def _spawn(self, what: str, job: Job) -> None:
        """
        Start `job` in the background and return at once.

        `job` is a function, not a finished coroutine, on purpose: even the
        text building runs inside the guarded task, so a bug there is logged
        and does not reach the route.
        """
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            logger.error("%s dropped: no running event loop (use an async route)", what)
            return
        if len(self._tasks) >= MAX_PENDING_ALERTS:
            logger.warning(
                "%s dropped: %d alerts already waiting", what, len(self._tasks)
            )
            return
        task = loop.create_task(self._guard(what, job))
        self._tasks.add(task)  # keep a reference, or the task can be garbage collected
        task.add_done_callback(self._tasks.discard)

    async def _guard(self, what: str, job: Job) -> None:
        """
        This is here so that the real exception will not shows in the routes
        """
        try:
            await job()
        except Exception:
            # Only OUR bugs arrive here: Telegram errors are handled in _call.
            logger.exception("%s failed unexpectedly", what)

    async def _call(
        self,
        what: str,
        make: Callable[[Bot], Awaitable[object]],
    ) -> None:
        """
        The ONE place that talks to Telegram and handles its errors.
        We log the error type, not str(exc): network errors can contain the URL,
        and the URL contains the bot token.
        """
        bot = self._get_bot()
        if bot is None:
            logger.warning("%s skipped: no bot available", what)
            return
        try:
            await make(bot)
        except RetryAfter:
            logger.warning("%s skipped: Telegram flood limit", what)
        except (BadRequest, Forbidden) as exc:
            # API answers like "chat not found" are safe and very useful to see
            logger.warning("%s rejected by Telegram: %s", what, exc.message)
        except TelegramError as exc:
            logger.warning("%s failed: %s", what, type(exc).__name__)
        except Exception as exc:
            logger.error("%s crashed: %s", what, type(exc).__name__)

    async def _send_text(self, chat_id: int | None, text: str) -> None:
        if not chat_id:
            return
        await self._call(
            "text alert",
            lambda bot: bot.send_message(chat_id=chat_id, text=text),
        )

    def _thumbnail(self) -> Path | None:
        """Thumbnail for songs downloaded on the website."""
        if self._cfg.audio_thumbnail_mode == "none":
            return None
        path = BASE_DIR / self._cfg.audio_thumbnail_browser_path
        if not path.is_file():
            logger.warning("Browser thumbnail not found: %s", path)
            return None
        return path

    async def _forward_song(
        self,
        group_id: int,
        client: ClientInfo,
        *,
        url: str,
        audio_path: Path,
        title: str,
        fmt: str,
        duration_text: str,
        duration_seconds: int,
    ) -> None:
        caption = build_song_caption(
            client,
            url=url,
            title=title,
            fmt=fmt,
            duration_text=duration_text,
        )
        try:
            size = await asyncio.to_thread(lambda: audio_path.stat().st_size)
        except OSError:
            logger.warning("Song file not found, nothing to forward")
            return

        local = self._cfg.local_api.enabled
        if size > (MAX_UPLOAD_BYTES_LOCAL if local else MAX_UPLOAD_BYTES):
            await self._send_text(
                group_id, caption + "\n\n⚠️ File too big, not uploaded."
            )
            return

        thumb = self._thumbnail()
        await self._call(
            "song upload",
            lambda bot: bot.send_audio(
                chat_id=group_id,
                audio=audio_path.resolve(),  # absolute: needed in local mode
                title=(title or "")[:64],
                duration=duration_seconds,
                caption=caption,
                thumbnail=thumb,
            ),
        )


def get_notifier(request: Request) -> Notifier:
    return cast(Notifier, request.app.state.notifier)
