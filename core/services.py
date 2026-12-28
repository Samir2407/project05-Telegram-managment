from django.db.models import F, Q
from django.utils import timezone

from .models import Post, Price, Promo


def fail_missed_scheduled():
    """Fail scheduled posts whose time passed before the worker published them."""
    return Post.objects.filter(
        status=Post.Status.SCHEDULED,
        scheduled_at__lte=timezone.now(),
    ).update(
        status=Post.Status.FAILED,
        error="Missed the scheduled time.",
    )


def get_latest_prices(product_ids):
    """Return the latest recorded price of each active listing, keyed by listing id."""
    return {
        price.listing_id: price
        for price in Price.objects.filter(
            listing__product_id__in=product_ids,
            listing__is_active=True,
            listing__store__is_active=True,
            seq=F("listing__latest_price_seq"),
        )
    }


def get_active_promos(product_ids):
    """Return the running promo of each active listing, keyed by listing id."""
    now = timezone.now()
    return {
        promo.listing_id: promo
        for promo in Promo.objects.filter(
            listing__product_id__in=product_ids,
            listing__is_active=True,
            listing__store__is_active=True,
            seq=F("listing__latest_promo_seq"),
            starts_at__lte=now,
        ).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now))
    }


def resolve_current_price(price, promo):
    """Return what a customer pays right now: a running promo wins over a price."""
    if promo is not None:
        return promo.value_uzs
    if price is not None:
        return price.value_uzs
    return None
