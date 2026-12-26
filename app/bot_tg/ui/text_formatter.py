"""
app/bot_tg/ui/text_formatter.py

Here different text format will be shown
"""

from html import escape

from app.config import BotConfig, get_settings
from app.features.suno.models import SongInfo
from app.shared.utils import get_random_demo_songs_links

from ..utils import escape_html

#
settings = get_settings()
SUNO_TARGET_DOMAIN = settings.external.suno_target_domain


def get_telegram_verification_success_message() -> str:
    return (
        "🎉 <b>Telegram Account Verified!</b>\n\n"
        "✅ Your Telegram account has been successfully linked "
        "to your web account.\n\n"
        "🔗 <b>Connection status:</b> Active\n"
        "👤 Your account is now connected and ready to use.\n\n"
        "🚀 You can now use this bot to interact with your "
        "Suno account directly from Telegram.\n\n"
        "✨ You're all set! Let's get started."
    )


def get_telegram_verification_failed_message() -> str:
    return (
        "⚠️ <b>Telegram Account Not Verified</b>\n\n"
        "❌ We couldn't verify this Telegram account with the "
        "account you used to generate this link.\n\n"
        "🔍 Please make sure you opened this bot using the "
        "Telegram connection link from your web account.\n\n"
        "💡 If you haven't linked your Telegram account yet, "
        "please go back to the website and generate a new "
        "connection link.\n\n"
        "🆘 If you believe this is a mistake, please contact support."
    )


def generate_song_details_only(
    song_data: SongInfo,
):

    song_title = escape(song_data.title)
    # song_id = escape(song_data.id)
    artist_name = escape(song_data.artist) if song_data.artist else "Unknown Artist"

    # Build clickable profile URL if handle exists, otherwise just show the name
    if song_data.artist_username:
        profile_url = f"https://suno.com/@{song_data.artist_username}"
        artist_display = f"<a href='{profile_url}'><b>{artist_name}</b></a>"
    else:
        artist_display = f"<b>{artist_name}</b>"

    duration_text = escape(song_data.duration) if song_data.duration else "N/A"
    created_text = escape(song_data.created_date) if song_data.created_date else "N/A"
    plays_text = f"{song_data.plays:,}" if song_data.plays is not None else "N/A"
    likes_text = f"{song_data.likes:,}" if song_data.likes is not None else "N/A"

    song_details = (
        f"🎧 <b>Title:</b> <a href='{song_data.song_url_for_browser}'><b>{song_title}</b></a>\n"
        f"🎤 <b>Artist:</b> {artist_display}\n"
        f"⏱️ <b>Duration:</b> <code>{duration_text}</code>\n"
        f"📅 <b>Released:</b> <code>{created_text}</code>\n"
        f"👀 <b>Plays:</b> <code>{plays_text}</code>"
        f" | "
        f"❤️ <b>Likes:</b> <code>{likes_text}</code>"
    )

    return song_details


def generate_successful_song_caption(
    song_info: SongInfo,
    star_cost: int | None = None,
) -> str:
    """
    The text to shows in caption when song data is fetched successfully
    Here this will generate and shows to the user
    """
    song_details_text = generate_song_details_only(
        song_data=song_info,
    )

    if star_cost:
        if settings.song.cost_applicable:
            cost_txt = (
                f"━━━━━━━━━━━━━━━━━━\n" f"💳 <b>Cost:</b> <b>{star_cost} Stars ⭐</b>"
            )

        else:
            cost_txt = (
                f"━━━━━━━━━━━━━━━━━━\n"
                f"\n💳 <b>{star_cost} Stars ⭐</b>\n"
                f"(🎁 <b>Limited Offer: 🆓 FREE DOWNLOAD!</b>)"
            )

    else:
        cost_txt = ""

    caption = (
        "🎵 <b>Song Details 👇👇👇</b>\n\n" f"{song_details_text}" f"\n" f"{cost_txt}"
    )

    return caption


def generate_non_suno_link_received_text(
    wrong_url: str,
) -> str:
    random_songs = get_random_demo_songs_links(3)
    links_formatted = "\n".join([f"<code>{link}</code>" for link in random_songs])

    txt = (
        f"⚠️ <b>Invalid Link Detected!</b>\n\n"
        f"Your link (<code>{wrong_url}</code>) does not match our platform "
        f"(<code>{SUNO_TARGET_DOMAIN}</code>).\n\n"
        f"💡 <i>Please send a valid song link directly from our website.</i>\n\n"
        f"Send Me Back Any Link From the Given List."
        f"📋 <b>Try copying one of these working demo links to test:</b>\n"
        f"{links_formatted}"
    )
    return txt


def generate_wrong_suno_link_received_text() -> str:
    """
    Generates a helpful error message when a user sends
    an invalid or unsupported Suno link,
    complete with working demo links for them to test.
    """

    random_songs = get_random_demo_songs_links(3)
    links_formatted = "\n".join([f"<code>{link}</code>" for link in random_songs])

    text = (
        "❌ <b>Invalid Song Link</b>\n\n"
        f"The link you sent doesn't appear to be a valid Suno song URL.\n\n"
        "💡 <b>Tip:</b> Make sure you are sending a direct link to an individual Suno song or track, rather than a profile or generator page.\n\n"
        "📋 <b>Try copying and testing one of these working demo links instead:</b>\n\n"
        f"{links_formatted}\n\n"
        "✨ <i>Send a valid link whenever you're ready!</i>"
    )
    return text


def generate_suno_link_received_confirmation_message(
    url: str,
):
    """
    When user send a suno link the first message it will send sayin
    him to wait until server verifies the song later this text will remove
    """

    txt = (
        f"🎵 <b>Suno Link Received!</b> ✨\n\n"
        f"🔗 <b>Source URL</b>\n"
        f'🔗 <a href="{url}"><b>Open Song in Suno App</b></a>\n\n'
        f"━━━━━━━━━━━━━━━━━━\n\n"
        f"🔍 <b>Fetching song details...</b>\n\n"
        f"⏳ Please wait while I:\n"
        f"• 🎧 Identify the song\n"
        f"• 🖼️ Fetch the cover artwork\n"
        f"• 🎵 Prepare the audio details\n"
        f"• 📥 Get everything ready for you\n\n"
        f"━━━━━━━━━━━━━━━━━━\n\n"
        f"🚀 <i>Almost there! Your song details will appear below shortly...</i> 🎶"
    )
    return txt


def generate_no_link_received_text() -> str:
    """
    Generates a helpful message when the user sends a message
    without any URL, including a few demo song links.
    """

    random_songs = get_random_demo_songs_links(3)
    links_formatted = "\n".join([f"🎵 <b>{link}</b>" for link in random_songs])

    return (
        "🔗 <b>No Song Link Found</b>\n\n"
        "I couldn't find a link in your message.\n\n"
        "📥 <b>How to use the bot:</b>\n"
        "Send me a direct link to a Suno song from our website, "
        "and I'll fetch the song details for you. 🎶\n\n"
        "💡 <b>No Song ???</b>\n"
        "Copy Paste One of the Song Link:\n\n"
        f"{links_formatted}\n\n"
    )


def generate_wrong_link_received_caption(
    wrong_url: str,
) -> str:
    caption = (
        "The link you sent isn't a valid <b>Suno song URL</b>.\n\n"
        "🔗 <b>Received:</b>\n"
        f"<code>{escape(wrong_url)}</code>\n\n"
        "👀 Here's a preview of the page that link opens.\n\n"
        "🎵 Please send a <b>Suno song link</b> if you'd like me to download the song."
    )
    return caption


def get_not_logged_in_message() -> str:
    return (
        "🔒 You are not logged in.\n\n"
        "Please log in to see your downloaded songs, "
        "or buy Premium to unlock your personal download history."
    )


def get_downloads_count_message(count: int) -> str:
    return f"🎵 You have {count} downloaded songs in your account."


def get_help_message(cfg: BotConfig) -> str:
    """
    The bot's own help message if set, else the default one.
    """

    if cfg.help_message:
        return cfg.help_message

    website = settings.app.WEBSITE_URL

    text = (
        "🤖 <b>Help Center</b>\n"
        "<i>Suno Song Downloader</i>\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "📥 <b>How to download a song</b>\n"
        "1️⃣ Open your song on Suno and copy the link\n"
        f"     (or get it from <b>{website}</b>)\n"
        "2️⃣ Paste the link here in the chat\n"
        "3️⃣ Wait a few seconds, and your song is ready! ✨\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "📌 <b>Commands</b>\n"
        "/start - Start the bot\n"
        "/help - Show this help\n"
        "/about - About this bot\n"
        "/settings - Your preferences\n"
        "/token - Link your web account\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "❓ <b>Not working?</b>\n"
        "• Make sure the link is a valid Suno song link\n"
        "• Send only one link at a time\n"
        "• Try again after a minute"
    )

    if cfg.help_account_username:
        username = cfg.help_account_username.removeprefix("@")
        text += f"\n\n💬 Still stuck? Contact support: @{username}"

    return text


def get_start_message(cfg: BotConfig, full_name: str) -> str:
    """
    The bot's own start message if set, else the default one.
    """
    name = escape_html(full_name)

    if cfg.start_message:
        return cfg.start_message.replace("{name}", name)

    links = "\n".join(f"🎵 <b>{link}</b>" for link in get_random_demo_songs_links(3))

    text = (
        f"👋 Thanks For Using This Bot <b>{name}</b>! 🎉\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "🔥 <b>WE'RE BACK — BETTER THAN EVER!</b> 🔥\n\n"
        "⚡ <b>Ultra-Fast Downloads</b>\n"
        "👑 <b>Premium Users:</b> Ultra-fast downloads in 5 Seconds\n"
        "🎧 <b>Unlimited Suno Song Downloads</b>\n"
        "💬 <b>24×7 Customer Support</b>\n"
        "🎶 <b>Simple, Fast & Easy to Use</b>\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "✅ <b>Already have a Suno link?</b>\n"
        "Just send song link & You will see the Surprise\n"
        "🤔 <b>Don't have a song link?</b>\n"
        "No worries! 😎 Copy any demo song link below and send it "
        "to the bot to start your download! 👇\n\n"
        f"{links}\n\n"
        "🚀 <b>SEND A SUNO LINK NOW AND LET THE MUSIC PLAY!</b> 🎧✨\n"
        f"Visit Our Website: {settings.app.WEBSITE_URL}"
    )

    if cfg.updates_channel:
        text += f"\n🔥 Join Our Channel: {cfg.updates_channel.html_link}"

    if cfg.intro_video_file_id:
        text += "\n<b>Watch This Video Below For More Information 👇👇👇</b>"

    return text


def get_about_message(cfg: BotConfig) -> str:
    text = (
        "ℹ️ <b>About This Bot</b> 🎶\n\n"
        "Download your <b>Suno AI songs</b> quickly and easily, "
        "right inside Telegram.\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "✨ <b>Features</b>\n"
        "⚡ Fast downloads\n"
        "🎧 Simple: just send a link\n"
        "👑 Premium: ultra-fast downloads\n"
        "💬 24×7 support\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "🛠 <b>Built with</b>\n"
        "Python 🐍 • python-telegram-bot • Linux 🐧\n\n"
        f"🌐 Website: <b>{settings.app.WEBSITE_URL}</b>"
    )

    if cfg.updates_channel:
        text += f"\n📢 Channel: {cfg.updates_channel.html_link}"

    return text


def get_token_message() -> str:
    return (
        "🔑 <b>Account Token</b>\n\n"
        "Link your Telegram with your account on "
        f"<b>{settings.app.WEBSITE_URL}</b>.\n\n"
        "📌 <b>How it will work</b>\n"
        "1️⃣ Generate your token on the website\n"
        "2️⃣ Send it here in the bot\n"
        "3️⃣ Your downloads will sync with your web account 🌐\n\n"
        "🚧 <i>Coming soon!</i>"
    )


settings_text = (
    "⚙️ <b>Settings</b>\n\n"
    "Soon you will be able to change:\n"
    "🎵 Audio quality and format\n"
    "🔔 Notification alerts\n"
    "📥 Download preferences\n\n"
    "━━━━━━━━━━━━━━━━━━\n"
    "🚧 <i>Coming soon! We are connecting the bot with the web app.</i>\n"
    "Stay tuned 🚀"
)


def get_settings_message() -> str:
    return settings_text
