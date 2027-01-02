from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from .models import Listing, Post, Price, Promo


def matches_search(search, *values):
    """Case-insensitive substring match for Russian and Uzbek text.

    SQLite's LIKE only folds ASCII case, so Cyrillic „кефир“/„Кефир“ would not match.
    """
    needle = search.casefold()
    return any(needle in (value or "").casefold() for value in values)


def fail_missed_scheduled():
    """Fail scheduled posts whose time passed before the worker published them."""
    return Post.objects.filter(
        status=Post.Status.SCHEDULED,
        scheduled_at__lte=timezone.now(),
    ).update(
        status=Post.Status.FAILED,
        error="Missed the scheduled time.",
    )


def _get_or_reactivate_listing(product, store):
    listing, _ = Listing.objects.get_or_create(product=product, store=store)
    reactivated = False
    if not listing.is_active:
        listing.is_active = True
        listing.save(update_fields=["is_active", "updated_at"])
        reactivated = True
    return listing, reactivated


def record_price_entry(product, store, value, starts_at):
    """Append a regular price to a product/store listing."""
    with transaction.atomic():
        listing, reactivated = _get_or_reactivate_listing(product, store)
        listing.record_price(value, starts_at=starts_at)
    return listing, reactivated


def record_promo_entry(product, store, value, old_value, starts_at, ends_at):
    """Append a promotion to a product/store listing."""
    with transaction.atomic():
        listing, reactivated = _get_or_reactivate_listing(product, store)
        listing.record_promo(
            value=value,
            old_value=old_value,
            starts_at=starts_at,
            ends_at=ends_at,
        )
    return listing, reactivated


def latest_started_price(price, today):
    """Return the newest price that has started, given the latest recorded row."""
    if price.starts_at <= today:
        return price
    return (
        Price.objects.filter(
            listing_id=price.listing_id,
            seq__lt=price.seq,
            starts_at__lte=today,
        )
        .order_by("-seq")
        .first()
    )


def latest_active_promo(promo, now):
    """Return the active promo for this listing, given the latest recorded row.

    A future row takes effect later, so walk back to the newest started promo.
    If that one has ended, the listing has no active promo.
    """
    if promo.starts_at > now:
        promo = (
            Promo.objects.filter(
                listing_id=promo.listing_id,
                seq__lt=promo.seq,
                starts_at__lte=now,
            )
            .order_by("-seq")
            .first()
        )
        if promo is None:
            return None
    if promo.ends_at is not None and promo.ends_at <= now:
        return None
    return promo


def get_latest_prices(product_ids):
    """Return the newest started price of each active listing, keyed by listing id."""
    today = timezone.localdate()
    latest = Price.objects.filter(
        listing__product_id__in=product_ids,
        listing__is_active=True,
        listing__store__is_active=True,
        seq=F("listing__latest_price_seq"),
    )
    prices = (latest_started_price(price, today) for price in latest)
    return {price.listing_id: price for price in prices if price is not None}


def get_active_promos(product_ids):
    """Return the running promo of each active listing, keyed by listing id."""
    now = timezone.now()
    latest = Promo.objects.filter(
        listing__product_id__in=product_ids,
        listing__is_active=True,
        listing__store__is_active=True,
        seq=F("listing__latest_promo_seq"),
    )
    promos = (latest_active_promo(promo, now) for promo in latest)
    return {promo.listing_id: promo for promo in promos if promo is not None}


def resolve_current_price(price, promo):
    """Return what a customer pays right now: a running promo wins over a price."""
    if promo is not None:
        return promo.value_uzs
    if price is not None:
        return price.value_uzs
    return None


def rank_store_rows(rows, value_key):
    """Mark the cheapest available rows and sort them for display."""
    available = [row for row in rows if row["available"]]
    cheapest = min(available, key=lambda row: row[value_key]) if available else None
    if cheapest is not None:
        for row in available:
            row["is_best"] = row[value_key] == cheapest[value_key]
    rows.sort(
        key=lambda row: (not row["available"], row[value_key] or 0, row["store_name"])
    )

    average_display = None
    if available:
        average = sum((row[value_key] for row in available), Decimal(0)) / len(available)
        average = average.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        average_display = f"{average:,.0f}"
    return available, cheapest, average_display


def get_product_comparison(product):
    """Return the store comparison for a product and its active listings."""
    listings = list(product.listings.select_related("store__city").order_by("store__name"))
    active_listings = [
        listing for listing in listings if listing.is_active and listing.store.is_active
    ]
    latest_prices = get_latest_prices([product.pk])
    active_promos = get_active_promos([product.pk])

    rows = []
    for listing in listings:
        store_available = listing.is_active and listing.store.is_active
        price = latest_prices.get(listing.pk) if store_available else None
        promo = active_promos.get(listing.pk) if store_available else None
        current_price = resolve_current_price(price, promo) if store_available else None

        previous_price = None
        price_at = None
        if promo is not None:
            previous_price = price.value_uzs if price is not None else promo.old_value_uzs
            price_at = timezone.localtime(promo.starts_at).date()
        elif price is not None:
            price_at = price.starts_at

        available = store_available and current_price is not None
        if not store_available:
            status = _("Not available at this store")
        elif current_price is None:
            status = _("No price recorded")
        else:
            status = ""

        promo_percent = None
        if promo is not None and previous_price and previous_price > promo.value_uzs:
            percent = ((previous_price - promo.value_uzs) / previous_price * 100).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
            if percent > 0:
                promo_percent = int(percent)

        previous_price_display = None
        if (
            promo is not None
            and previous_price is not None
            and current_price is not None
            and previous_price > current_price
        ):
            previous_price_display = f"{previous_price:,.0f}"

        rows.append(
            {
                "listing": listing,
                "store_name": f"{listing.store.name} · {listing.store.city.name}",
                "available": available,
                "status": status,
                "price": current_price,
                "price_display": (f"{current_price:,.0f}" if current_price is not None else None),
                "previous_price_display": previous_price_display,
                "starts_at": price_at,
                "promo_percent": promo_percent,
                "has_promo": promo is not None,
                "is_best": False,
                "date_display": None,
            }
        )

    available_rows, cheapest, average_display = rank_store_rows(rows, "price")
    for row in rows:
        if not row["available"]:
            continue
        day = row["starts_at"]
        row["date_display"] = f"{day.day} {date_format(day, 'M')}"
    return active_listings, rows, available_rows, cheapest, average_display


def get_price_chart_data(listing, today, days):
    """Return the price history chart for one listing over the given number of days."""
    start_date = today - timedelta(days=days - 1)
    chart_days = [start_date + timedelta(days=offset) for offset in range(days)]
    labels = [f"{day.day} {date_format(day, 'M')}" for day in chart_days]
    prices_by_day = dict(
        Price.objects.filter(
            listing=listing,
            starts_at__lte=today,
        )
        .order_by("starts_at", "seq")
        .values_list("starts_at", "value_uzs")
    )

    last_price = None
    for day in sorted(prices_by_day):
        if day > start_date:
            break
        last_price = prices_by_day[day]

    values = []
    for day in chart_days:
        if day in prices_by_day:
            last_price = prices_by_day[day]
        values.append(float(last_price) if last_price is not None else None)

    return (
        {"labels": labels, "values": values}
        if any(value is not None for value in values)
        else {"labels": [], "values": []}
    )


def get_basket_comparison(basket):
    """Return the basket items and per-store totals for comparison."""
    items = list(basket.items.select_related("product").order_by("product__name"))
    product_ids = [item.product_id for item in items]

    # Every store that sells at least one product of the basket is a candidate.
    listings = {
        (listing.store_id, listing.product_id): listing
        for listing in Listing.objects.filter(product_id__in=product_ids).select_related(
            "store__city"
        )
    }
    stores = {listing.store_id: listing.store for listing in listings.values()}

    latest_prices = get_latest_prices(product_ids)
    active_promos = get_active_promos(product_ids)

    rows = []
    for store in stores.values():
        total = Decimal(0)
        prices = {}
        missing_count = 0
        for item in items:
            listing = listings.get((store.pk, item.product_id))
            current_price = None
            if listing is not None and listing.is_active and listing.store.is_active:
                current_price = resolve_current_price(
                    latest_prices.get(listing.pk),
                    active_promos.get(listing.pk),
                )
            if current_price is None:
                missing_count += 1
            else:
                prices[item.pk] = current_price
                total += current_price * item.quantity

        available = missing_count == 0
        rows.append(
            {
                "store": store,
                "store_name": f"{store.name} · {store.city.name}",
                "available": available,
                "total": total if available else None,
                "total_display": f"{total:,.0f}" if available else None,
                "prices": prices,
                "missing_count": missing_count,
                "is_best": False,
                "is_selected": False,
            }
        )

    available_rows, cheapest, average_display = rank_store_rows(rows, "total")
    return items, rows, available_rows, cheapest, average_display
