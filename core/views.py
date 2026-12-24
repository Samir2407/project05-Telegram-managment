from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.contrib import messages
from django.db.models import Count, F, Q
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import (
    BrandForm,
    CategoryForm,
    CityForm,
    ListingActiveForm,
    ListingForm,
    PriceForm,
    ProductForm,
    PromoForm,
    StoreForm,
)
from .models import Brand, Category, City, Listing, Price, Product, Promo, Store


def dashboard(request):
    today = timezone.localdate()
    now = timezone.now()

    active_stores = Store.objects.filter(is_active=True)
    active_promos = Promo.objects.filter(
        listing__is_active=True,
        listing__store__is_active=True,
        listing__latest_promo_seq=F("seq"),
        starts_at__lte=now,
    ).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now))
    promo_stats = active_promos.aggregate(
        total=Count("id"),
        ending_soon=Count(
            "id",
            filter=Q(ends_at__isnull=False, ends_at__lte=now + timedelta(hours=48)),
        ),
    )

    first_day = today - timedelta(days=27)
    window_start = timezone.make_aware(datetime.combine(first_day, time.min))
    window_end = timezone.make_aware(datetime.combine(first_day + timedelta(days=28), time.min))
    per_day = {
        row["day"]: row["total"]
        for row in Price.objects.filter(
            recorded_at__gte=window_start,
            recorded_at__lt=window_end,
        )
        .annotate(day=TruncDate("recorded_at"))
        .values("day")
        .annotate(total=Count("id"))
    }

    week_days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    week = {
        "labels": [day.strftime("%a") for day in week_days],
        "values": [per_day.get(day, 0) for day in week_days],
    }

    month_labels = []
    month_values = []
    for index in range(4):
        bucket_start = first_day + timedelta(days=7 * index)
        month_labels.append(f"{bucket_start.strftime('%b')} {bucket_start.day}")
        month_values.append(
            sum(per_day.get(bucket_start + timedelta(days=offset), 0) for offset in range(7))
        )

    product_count = Product.objects.count()
    return render(
        request,
        "dashboard.html",
        {
            "today": today,
            "product_count": product_count,
            "store_count": active_stores.count(),
            "city_count": City.objects.filter(stores__is_active=True).distinct().count(),
            "category_count": Product.objects.values("category_id").distinct().count(),
            "promo_count": promo_stats["total"],
            "ending_soon": promo_stats["ending_soon"],
            "chart_data": {
                "initialPeriod": "week",
                "unit": "entries",
                "periods": {
                    "week": week,
                    "month": {"labels": month_labels, "values": month_values},
                },
            },
        },
    )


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
        "product_list.html",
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
    now = timezone.now()
    today = timezone.localdate()
    listings = list(product.listings.select_related("store__city").order_by("store__name"))

    # Fetch the latest price and promo for every active listing in two queries.
    active_listings = [
        listing for listing in listings if listing.is_active and listing.store.is_active
    ]
    latest_prices = {
        price.listing_id: price
        for price in Price.objects.filter(
            listing__product=product,
            listing__is_active=True,
            listing__store__is_active=True,
            seq=F("listing__latest_price_seq"),
        )
    }
    active_promos = {
        promo.listing_id: promo
        for promo in Promo.objects.filter(
            listing__product=product,
            listing__is_active=True,
            listing__store__is_active=True,
            seq=F("listing__latest_promo_seq"),
            starts_at__lte=now,
        ).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now))
    }

    rows = []
    for listing in listings:
        store_available = listing.is_active and listing.store.is_active
        price = latest_prices.get(listing.pk) if store_available else None
        promo = active_promos.get(listing.pk) if store_available else None

        if promo is not None:
            current_price = promo.value_uzs
            previous_price = price.value_uzs if price is not None else promo.old_value_uzs
            price_at = timezone.localtime(promo.starts_at).date()
        elif price is not None:
            current_price = price.value_uzs
            previous_price = None
            price_at = price.starts_at
        else:
            current_price = None
            previous_price = None
            price_at = None

        available = store_available and current_price is not None
        if not store_available:
            status = "Not available at this store"
        elif current_price is None:
            status = "No price recorded"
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
            row["date_display"] = f"{day.day} {day.strftime('%b')}"

    lowest_price_display = f"{cheapest['price']:,.0f}" if cheapest is not None else None
    lowest_store = cheapest["store_name"] if cheapest is not None else None

    average_display = None
    if available_rows:
        average = sum((row["price"] for row in available_rows), Decimal(0)) / len(available_rows)
        average = average.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        average_display = f"{average:,.0f}"

    change_display = "—"
    change_label = ""
    change_tone = ""
    change_context = "no current prices"
    if cheapest is not None:
        baseline = (
            Price.objects.filter(
                listing=cheapest["listing"],
                starts_at__lte=today - timedelta(days=30),
            )
            .order_by("-starts_at", "-seq")
            .first()
        )
        if baseline is None or baseline.value_uzs == 0:
            change_context = "not enough history"
        else:
            percent = (
                (cheapest["price"] - baseline.value_uzs) / baseline.value_uzs * 100
            ).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            if percent < 0:
                change_display = f"−{abs(percent):.1f}%"
                change_label = "cheaper"
                change_tone = "positive"
            elif percent > 0:
                change_display = f"+{percent:.1f}%"
                change_label = "more expensive"
                change_tone = "negative"
            else:
                change_display = "0.0%"
            change_context = (
                "at the cheapest store, incl. current promo"
                if cheapest["has_promo"]
                else "at the cheapest store"
            )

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
    labels = [f"{day.day} {day.strftime('%b')}" for day in chart_days]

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
        "product_detail.html",
        {
            "today": today,
            "product_count": Product.objects.count(),
            "product": product,
            "rows": rows,
            "lowest_price_display": lowest_price_display,
            "lowest_store": lowest_store,
            "average_display": average_display,
            "available_count": len(available_rows),
            "total_count": len(rows),
            "change_display": change_display,
            "change_label": change_label,
            "change_tone": change_tone,
            "change_context": change_context,
            "range_key": range_key,
            "selected_listing_id": selected_listing.pk if selected_listing else None,
            "has_active_listings": bool(active_listings),
            "selected_store_name": selected_store_name,
            "chart_data": chart_data,
        },
    )


def settings(request):
    return render(
        request,
        "settings.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "cities": City.objects.all(),
            "categories": Category.objects.all(),
            "brands": Brand.objects.all(),
            "city_form": CityForm(auto_id="city_%s"),
            "category_form": CategoryForm(auto_id="category_%s"),
            "brand_form": BrandForm(auto_id="brand_%s"),
        },
    )


@require_POST
def city_create(request):
    form = CityForm(request.POST)
    if form.is_valid():
        form.save()
        messages.success(request, "City added.")
    else:
        messages.error(request, "City was not added. A city with that name may already exist.")
    return redirect("settings")


@require_POST
def category_create(request):
    form = CategoryForm(request.POST)
    if form.is_valid():
        form.save()
        messages.success(request, "Category added.")
    else:
        messages.error(
            request,
            "Category was not added. A category with that name may already exist.",
        )
    return redirect("settings")


@require_POST
def brand_create(request):
    form = BrandForm(request.POST)
    if form.is_valid():
        form.save()
        messages.success(request, "Brand added.")
    else:
        messages.error(request, "Brand was not added. A brand with that name may already exist.")
    return redirect("settings")


def store_list(request):
    return render(
        request,
        "store_list.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "stores": Store.objects.select_related("city").order_by("name"),
        },
    )


def store_create(request):
    form = StoreForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        store = form.save()
        messages.success(request, f"Store “{store.name}” added.")
        return redirect("store_list")
    return render(
        request,
        "store_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": "Add store",
            "form": form,
        },
    )


def store_edit(request, pk):
    store = get_object_or_404(Store, pk=pk)
    form = StoreForm(request.POST or None, instance=store)
    if request.method == "POST" and form.is_valid():
        store = form.save()
        messages.success(request, f"Store “{store.name}” updated.")
        return redirect("store_list")
    return render(
        request,
        "store_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": f"Edit {store.name}",
            "form": form,
        },
    )


def product_create(request):
    form = ProductForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, f"Product “{product.name}” added.")
        return redirect("product_detail", pk=product.pk)
    return render(
        request,
        "product_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": "Add product",
            "form": form,
        },
    )


def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, instance=product)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, f"Product “{product.name}” updated.")
        return redirect("product_detail", pk=product.pk)
    return render(
        request,
        "product_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": f"Edit {product.name}",
            "product": product,
            "form": form,
        },
    )


def listing_create(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    form = ListingForm(
        request.POST or None,
        product=product,
        instance=Listing(product=product),
    )
    if request.method == "POST" and form.is_valid():
        listing = form.save()
        messages.success(request, f"{product.name} is now listed at {listing.store.name}.")
        return redirect("product_detail", pk=product.pk)
    return render(
        request,
        "listing_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "product": product,
            "page_title": "Add store",
            "form": form,
        },
    )


def listing_edit(request, pk):
    listing = get_object_or_404(
        Listing.objects.select_related("product", "store"),
        pk=pk,
    )
    form = ListingActiveForm(
        request.POST if request.method == "POST" else None,
        instance=listing,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Listing for {listing.store.name} updated.")
        return redirect("product_detail", pk=listing.product_id)
    return render(
        request,
        "listing_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "product": listing.product,
            "listing": listing,
            "page_title": "Edit listing",
            "form": form,
        },
    )


def price_create(request, listing_id):
    listing = get_object_or_404(
        Listing.objects.select_related("product", "store__city"),
        pk=listing_id,
    )
    form = PriceForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        listing.record_price(
            form.cleaned_data["value_uzs"],
            starts_at=form.cleaned_data["starts_at"],
        )
        messages.success(request, f"New price recorded for {listing.store.name}.")
        return redirect("product_detail", pk=listing.product_id)
    return render(
        request,
        "price_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "product": listing.product,
            "listing": listing,
            "page_title": "Record price",
            "form": form,
        },
    )


def promo_create(request, listing_id):
    listing = get_object_or_404(
        Listing.objects.select_related("product", "store__city"),
        pk=listing_id,
    )
    form = PromoForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        listing.record_promo(
            value=form.cleaned_data["value_uzs"],
            old_value=form.cleaned_data["old_value_uzs"],
            starts_at=form.cleaned_data["starts_at"],
            ends_at=form.cleaned_data["ends_at"],
        )
        messages.success(request, f"Promo recorded for {listing.store.name}.")
        return redirect("product_detail", pk=listing.product_id)
    return render(
        request,
        "promo_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "product": listing.product,
            "listing": listing,
            "page_title": "Record promo",
            "form": form,
        },
    )
