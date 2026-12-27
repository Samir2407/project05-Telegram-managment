import asyncio
import logging

from django.core.management.base import BaseCommand

from core.worker import main


class Command(BaseCommand):
    help = "Publish scheduled posts and manage discussion comments."

    def handle(self, *args, **options):
        logging.basicConfig(level=logging.INFO)
        asyncio.run(main())
