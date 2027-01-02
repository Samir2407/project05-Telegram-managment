from decimal import ROUND_HALF_UP, Decimal

from django.db import models, transaction
from django.db.models import F
from django.template.loader import render_to_string
from django.utils import timezone, translation
from django.utils.translation import gettext_lazy as _

from .models import Language, Post, Promo, Rubric
from .services import (
    get_basket_comparison,
    get_latest_prices,
    get_product_comparison,
    latest_active_promo,
)

DEFAULT_LIMIT = 10


class GeneratorKind(models.TextChoices):
    PROMOTION = "promo", _("Promotions post")
    PRICE = "price", _("Price post")
    BASKET = "basket", _("Basket ranking")
    NEW_STORE = "new_store", _("New store")


RANKED_KINDS = {
    GeneratorKind.PROMOTION,
    GeneratorKind.PRICE,
    GeneratorKind.BASKET,
}

TEMPLATES = {
    GeneratorKind.PROMOTION: "core/generated/promotion.txt",
    GeneratorKind.PRICE: "core/generated/price.txt",
    GeneratorKind.BASKET: "core/generated/basket.txt",
    GeneratorKind.NEW_STORE: "core/generated/new_store.txt",
}

RUBRICS = {
    GeneratorKind.PROMOTION: Rubric.PROMO.value,
    GeneratorKind.PRICE: Rubric.PRICE.value,
    GeneratorKind.BASKET: Rubric.COMPARE.value,
    GeneratorKind.NEW_STORE: Rubric.NEWS.value,
}


class GeneratorError(Exception):
    """The chosen source currently has nothing to generate a post from."""


def _discount_percent(previous, current):
    if previous is None or previous <= current:
        return None
    percent = ((previous - current) / previous * 100).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    return int(percent) if percent > 0 else None


def _promotion_rows(city=None, store=None, **kwargs):
    now = timezone.now()
    promos = (
        Promo.objects.filter(
            listing__is_active=True,
            listing__store__is_active=True,
            seq=F("listing__latest_promo_seq"),
        )
        .select_related("listing__product", "listing__store__city")
    )
    if store is not None:
        promos = promos.filter(listing__store=store)
        scope = store.name
    else:
        promos = promos.filter(listing__store__city=city)
        scope = city.name

    promos = [
        active
        for promo in promos
        if (active := latest_active_promo(promo, now)) is not None
    ]
    if not promos:
        raise GeneratorError(_("There are no active promotions for this selection."))

    latest_prices = get_latest_prices({promo.listing.product_id for promo in promos})
    rows = []
    for promo in promos:
        listing = promo.listing
        latest_price = latest_prices.get(listing.pk)
        old_price = promo.old_value_uzs
        if old_price is None and latest_price is not None:
            old_price = latest_price.value_uzs
        percent = _discount_percent(old_price, promo.value_uzs)
        if percent is None:
            old_price = None
        rows.append(
            {
                "product": listing.product,
                "store": listing.store,
                "city": listing.store.city,
                "product_name": listing.product.name,
                "store_name": listing.store.name,
                "price": promo.value_uzs,
                "old_price": old_price if percent is not None else None,
                "percent": percent,
                "ends": promo.ends_at,
            }
        )

    rows.sort(
        key=lambda row: (
            row["percent"] is None,
            -(row["percent"] or 0),
            row["product_name"].casefold(),
            row["store_name"].casefold(),
        )
    )
    return {"context": {"scope": scope}, "rows": rows}


def _price_rows(product=None, **kwargs):
    _active, _rows, available_rows, _cheapest, _average = get_product_comparison(
        product
    )
    if not available_rows:
        raise GeneratorError(_("This product has no current prices at active stores."))
    rows = []
    for row in available_rows:
        store = row["listing"].store
        rows.append(
            {
                "store": store,
                "city": store.city,
                "store_name": row["store_name"],
                "price": row["price"],
            }
        )
    rows.sort(key=lambda row: (row["price"], row["store_name"].casefold()))
    return {
        "context": {"product": product, "product_name": product.name},
        "rows": rows,
        "products": {product},
    }


def _basket_rows(basket=None, city=None, **kwargs):
    items, _rows, available_rows, _cheapest, _average = get_basket_comparison(basket)
    rows = []
    for row in available_rows:
        store = row["store"]
        if store.city_id != city.pk:
            continue
        rows.append(
            {
                "store": store,
                "city": store.city,
                "store_name": row["store_name"],
                "total": row["total"],
            }
        )
    if not rows:
        raise GeneratorError(
            _("No store in this city has the whole basket priced.")
        )
    rows.sort(key=lambda row: (row["total"], row["store_name"].casefold()))
    return {
        "context": {"basket": basket, "city": city},
        "rows": rows,
        "cities": {city},
        "products": {item.product for item in items},
    }


def _new_store_rows(store=None, **kwargs):
    if store is None or not store.is_new:
        raise GeneratorError(_("Choose a store marked as new."))
    return {
        "context": {"store": store},
        "rows": [{"store": store, "city": store.city}],
    }


BUILDERS = {
    GeneratorKind.PROMOTION: _promotion_rows,
    GeneratorKind.PRICE: _price_rows,
    GeneratorKind.BASKET: _basket_rows,
    GeneratorKind.NEW_STORE: _new_store_rows,
}


def build_draft(
    kind,
    *,
    language,
    limit=DEFAULT_LIMIT,
    product=None,
    basket=None,
    city=None,
    store=None,
):
    """Query the source data and create an editable draft from it."""
    if kind not in BUILDERS:
        raise ValueError("Unknown generator kind.")

    data = BUILDERS[kind](
        product=product,
        basket=basket,
        city=city,
        store=store,
    )
    selected = data["rows"][:limit]
    context = {
        **data["context"],
        "rows": selected,
        "shown": len(selected),
        "total": len(data["rows"]),
        "omitted": len(data["rows"]) - len(selected),
    }

    if language == Language.RU.value:
        product = context.get("product")
        if product is not None and product.name_ru:
            context["product_name"] = product.name_ru
        for row in selected:
            product = row.get("product")
            if product is not None and product.name_ru:
                row["product_name"] = product.name_ru

    cities = set(data.get("cities", ()))
    stores = set(data.get("stores", ()))
    products = set(data.get("products", ()))
    for row in selected:
        if row.get("city") is not None:
            cities.add(row["city"])
        if row.get("store") is not None:
            stores.add(row["store"])
        if row.get("product") is not None:
            products.add(row["product"])

    with translation.override(language):
        text = render_to_string(TEMPLATES[kind], context).strip()

    with transaction.atomic():
        post = Post.objects.create(
            rubric=RUBRICS[kind],
            language=language,
            text=text,
        )
        post.cities.set(cities)
        post.stores.set(stores)
        post.products.set(products)
    return post
