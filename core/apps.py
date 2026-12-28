from django.apps import AppConfig
from django.core.signals import request_started
from django.db.utils import OperationalError, ProgrammingError

_reconciled = False


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = 'core'

    def ready(self):
        # Django discourages database queries in ready(), so reconcile when the
        # UI handles its first request instead.
        request_started.connect(self._reconcile_posts, dispatch_uid="core.reconcile_posts")

    @staticmethod
    def _reconcile_posts(sender, **kwargs):
        global _reconciled
        if _reconciled:
            return

        from .services import fail_missed_scheduled

        try:
            fail_missed_scheduled()
        except (OperationalError, ProgrammingError):
            # The database may not be migrated yet.
            return
        _reconciled = True
