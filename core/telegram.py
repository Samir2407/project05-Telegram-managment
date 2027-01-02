"""Telegram logic shared by the web app and the worker."""
import html
import logging
import re
from datetime import timedelta

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import FSInputFile
from asgiref.sync import async_to_sync, sync_to_async
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext as _

from core.models import SubscriberCount

log = logging.getLogger(__name__)

TEXT_LIMIT = 4096
CAPTION_LIMIT = 1024
COUNT_TTL = timedelta(minutes=10)


def make_bot():
    return Bot(settings.TELEGRAM_BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


# --- text (no network) ---

HASHTAG_BODY = re.compile(r"\w+")  # letters, digits, underscores, Unicode aware


def check_hashtag(value):
    """For form validation: return an error message or None."""
    if not value.startswith("#"):
        return _("A hashtag must start with #, for example #qöqon.")
    body = value[1:]
    if not body:
        return _("A hashtag needs a word after #.")
    if not HASHTAG_BODY.fullmatch(body):
        return _("A hashtag can contain only letters, digits and underscores.")
    if not any(char.isalpha() for char in body):
        return _("A hashtag must contain at least one letter.")
    return None


def append_tags(text, tags):
    """Return the text with the hashtags on a separate line after it."""
    text = text.strip()
    tags = tags.strip()
    if not text:
        return tags
    if not tags:
        return text
    return f"{text}\n\n{tags}"


def check_length(text, tags, has_photo):
    """For form validation: return an error message or None."""
    limit = CAPTION_LIMIT if has_photo else TEXT_LIMIT
    # Telegram counts UTF-16 units, so most emoji count as 2
    length = len(append_tags(text, tags).encode("utf-16-le")) // 2
    if length > limit:
        return f"{length} / {limit}"
    return None


def hashtags_for(rubric, cities, extra_hashtags):
    """The hashtags for post content: its rubric, city tags and extra tags."""
    tags = [f"#{rubric}"] if rubric else []
    tags.extend(city.hashtag for city in cities)
    tags.extend(extra_hashtags.split())
    # Telegram tags are case-insensitive, so the first spelling wins
    unique = {}
    for tag in tags:
        unique.setdefault(tag.lower(), tag)
    return " ".join(unique.values())


def hashtags(post):
    """The hashtags for a post: its rubric, city tags and extra tags."""
    return hashtags_for(post.rubric, post.cities.all(), post.extra_hashtags)


def render(post):
    """HTML that is sent to Telegram, also used for the preview."""
    return html.escape(append_tags(post.text, hashtags(post)), quote=False)


# --- Telegram calls ---

async def send(bot, chat_id, post):
    """Send the post to a chat and return the message id."""
    body = await sync_to_async(render)(post)
    if post.photo:
        message = await bot.send_photo(chat_id, FSInputFile(post.photo.path), caption=body)
    else:
        message = await bot.send_message(chat_id, body)
    return message.message_id


async def delete_discussion_copy(bot, message_id):
    """Turn comments off by deleting the post's copy in the discussion group."""
    channel = await bot.get_chat(settings.TELEGRAM_CHANNEL_ID)
    await bot.delete_message(channel.linked_chat_id, message_id)


# --- for Django views (sync) ---

@async_to_sync
async def send_preview_to_operator(post):
    """Send the post to the operator's private chat, not to the channel."""
    async with make_bot() as bot:
        return await send(bot, settings.TELEGRAM_OPERATOR_CHAT_ID, post)


@async_to_sync
async def remove_comments(post):
    """Turn comments off for an already published post."""
    if not post.discussion_message_id:
        raise ValueError(_("The worker has not seen this post in the discussion group"))
    async with make_bot() as bot:
        await delete_discussion_copy(bot, post.discussion_message_id)
    post.comments_enabled = False
    await post.asave(update_fields=["comments_enabled"])


@async_to_sync
async def fetch_subscriber_count():
    async with make_bot() as bot:
        return await bot.get_chat_member_count(settings.TELEGRAM_CHANNEL_ID, request_timeout=3)


def get_subscriber_count():
    """Cached for 10 minutes. Old value if Telegram fails, None if there is none."""
    cached = SubscriberCount.objects.filter(pk=1).first()
    if cached and timezone.now() - cached.updated_at < COUNT_TTL:
        return cached.count
    try:
        count = fetch_subscriber_count()
    except Exception:
        log.exception("Could not get the subscriber count")
        return cached.count if cached else None
    SubscriberCount.objects.update_or_create(pk=1, defaults={"count": count})
    return count
