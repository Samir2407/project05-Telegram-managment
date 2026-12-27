"""Publishes due posts and manages comments: python -m bot.worker"""
import asyncio
import logging
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()  # must run before anything that imports models

from aiogram import Dispatcher, F
from aiogram.types import Message
from django.conf import settings
from django.utils import timezone

from bot import tg
from core.models import Post

log = logging.getLogger(__name__)

TICK_SECONDS = 20


async def fail_interrupted():
    """A post left in 'publishing' may already be in the channel, so never resend it."""
    await Post.objects.filter(status=Post.Status.PUBLISHING).aupdate(
        status=Post.Status.FAILED,
        error="Worker stopped while sending. Check the channel before rescheduling.",
    )


async def publish_due(bot, lock):
    due = Post.objects.filter(status=Post.Status.SCHEDULED, scheduled_at__lte=timezone.now())
    ids = [pk async for pk in due.order_by("scheduled_at").values_list("pk", flat=True)]
    for pk in ids:
        # atomic claim: a post can leave 'scheduled' only once
        if not await due.filter(pk=pk).aupdate(status=Post.Status.PUBLISHING):
            continue
        post = await Post.objects.aget(pk=pk)
        # the listener waits for this lock, so it always finds the saved message id
        async with lock:
            try:
                post.telegram_message_id = await tg.send(bot, settings.TELEGRAM_CHANNEL_ID, post)
            except Exception as e:
                log.exception("Post %s failed", pk)
                post.status, post.error = Post.Status.FAILED, str(e)
            else:
                post.status, post.error = Post.Status.PUBLISHED, ""
                post.published_at = timezone.now()
            await post.asave(
                update_fields=["status", "error", "telegram_message_id", "published_at"]
            )


async def on_channel_copy(message: Message, bot, lock):
    """A channel post has appeared in the discussion group."""
    origin = message.forward_origin
    if str(settings.TELEGRAM_CHANNEL_ID) not in (str(origin.chat.id), f"@{origin.chat.username}"):
        return
    async with lock:
        post = await Post.objects.filter(telegram_message_id=origin.message_id).afirst()
    if post is None:
        return
    post.discussion_message_id = message.message_id
    await post.asave(update_fields=["discussion_message_id"])
    if post.comments_enabled:
        return
    try:
        await tg.delete_discussion_copy(bot, message.message_id)
    except Exception as e:
        log.exception("Comments of post %s were not removed", post.pk)
        post.error = f"Comments were not removed: {e}"
        await post.asave(update_fields=["error"])


async def run_scheduler(bot, lock):
    while True:
        try:
            await publish_due(bot, lock)
        except Exception:
            log.exception("Scheduler tick failed")
        await asyncio.sleep(TICK_SECONDS)


async def main():
    await fail_interrupted()
    lock = asyncio.Lock()
    dispatcher = Dispatcher(lock=lock)
    dispatcher.message.register(on_channel_copy, F.is_automatic_forward)
    async with tg.make_bot() as bot:
        scheduler = asyncio.create_task(run_scheduler(bot, lock))
        try:
            await dispatcher.start_polling(bot)
        finally:
            scheduler.cancel()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
