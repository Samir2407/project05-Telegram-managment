from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from ..forms import ProductForm
from ..models import Price, Product
from ..services import get_active_promos, get_latest_prices, resolve_current_price


def product_list(request):
    search = request.GET.get("search", "").strip()
    products = (
        Product.objects.select_related("category", "brand")
        .annotate(
            active_listings=Count(
                "listings",
                filter=Q(listings__is_active=True, listings__store__is_active=True),
            )
        )
        .order_by("name")
    )
    if search:
        products = products.filter(
            Q(name__icontains=search)
            | Q(brand__name__icontains=search)
            | Q(category__name__icontains=search)
        )

    return render(
        request,
        "core/product_list.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "products": products,
            "search": search,
        },
    )


def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.select_related("category", "brand"),
        pk=pk,
    )
    today = timezone.localdate()
    listings = list(product.listings.select_related("store__city").order_by("store__name"))

    # Fetch the latest price and promo for every active listing.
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

    available_rows = [row for row in rows if row["available"]]
    cheapest = min(available_rows, key=lambda row: row["price"]) if available_rows else None

    if cheapest is not None:
        for row in rows:
            if row["available"]:
                row["is_best"] = row["price"] == cheapest["price"]
        rows.sort(
            key=lambda row: (
                not row["available"],
                row["price"] if row["price"] is not None else 0,
                row["store_name"],
            )
        )
        for row in rows:
            if not row["available"]:
                continue
            day = row["starts_at"]
            row["date_display"] = f"{day.day} {date_format(day, 'M')}"

    average_display = None
    if available_rows:
        average = sum((row["price"] for row in available_rows), Decimal(0)) / len(available_rows)
        average = average.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        average_display = f"{average:,.0f}"

    requested_listing = request.GET.get("listing", "")
    selected_listing = next(
        (listing for listing in active_listings if str(listing.pk) == requested_listing),
        None,
    )
    if selected_listing is None:
        if cheapest is not None:
            selected_listing = cheapest["listing"]
        elif active_listings:
            selected_listing = active_listings[0]

    requested_range = request.GET.get("range", "30")
    days = {"7": 7, "30": 30, "90": 90}.get(requested_range, 30)
    range_key = str(days)
    start_date = today - timedelta(days=days - 1)
    chart_days = [start_date + timedelta(days=offset) for offset in range(days)]
    labels = [f"{day.day} {date_format(day, 'M')}" for day in chart_days]

    values = []
    selected_store_name = None
    if selected_listing is not None:
        selected_store_name = f"{selected_listing.store.name} · {selected_listing.store.city.name}"
        prices_by_day = dict(
            Price.objects.filter(
                listing=selected_listing,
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

    chart_data = (
        {"labels": labels, "values": values}
        if any(value is not None for value in values)
        else {"labels": [], "values": []}
    )

    return render(
        request,
        "core/product_detail.html",
        {
            "today": today,
            "product_count": Product.objects.count(),
            "product": product,
            "rows": rows,
            "average_display": average_display,
            "available_count": len(available_rows),
            "total_count": len(rows),
            "range_key": range_key,
            "selected_listing_id": selected_listing.pk if selected_listing else None,
            "has_active_listings": bool(active_listings),
            "selected_store_name": selected_store_name,
            "chart_data": chart_data,
        },
    )


def product_create(request):
    form = ProductForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, _("Product “%(name)s” added.") % {"name": product.name})
        return redirect("product_detail", pk=product.pk)
    return render(
        request,
        "core/product_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Add product"),
            "form": form,
        },
    )


def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, instance=product)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, _("Product “%(name)s” updated.") % {"name": product.name})
        return redirect("product_detail", pk=product.pk)
    return render(
        request,
        "core/product_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Edit %(name)s") % {"name": product.name},
            "product": product,
            "form": form,
        },
    )
