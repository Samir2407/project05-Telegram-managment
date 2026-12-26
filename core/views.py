from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlencode

from django.contrib import messages
from django.db.models import Count, F, Q
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import (
    BasketForm,
    BasketItemForm,
    BasketItemQuantityForm,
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
from .models import Basket, BasketItem, Brand, Category, City, Listing, Price, Product, Promo, Store
from .services import get_active_promos, get_latest_prices, resolve_current_price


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


def build_basket_detail_url(basket_id, tab=None, store=None):
    """Return the basket detail URL with the view state we want to keep."""
    params = {}
    if tab:
        params["tab"] = tab
    if store:
        params["store"] = store
    query = urlencode(params)
    return reverse("basket_detail", args=[basket_id]) + (f"?{query}" if query else "")


def basket_list(request):
    baskets = Basket.objects.annotate(item_count=Count("items")).order_by("name")
    return render(
        request,
        "basket_list.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "baskets": baskets,
        },
    )


def basket_create(request):
    form = BasketForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        basket = form.save()
        messages.success(request, f"Basket “{basket.name}” added.")
        return redirect(reverse("basket_detail", args=[basket.pk]) + "?tab=items")
    return render(
        request,
        "basket_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": "Add basket",
            "form": form,
            "cancel_url": reverse("basket_list"),
        },
    )


def basket_edit(request, pk):
    basket = get_object_or_404(Basket, pk=pk)
    basket_url = build_basket_detail_url(
        basket.pk,
        tab=request.GET.get("tab"),
        store=request.GET.get("store"),
    )
    form = BasketForm(request.POST or None, instance=basket)
    if request.method == "POST" and form.is_valid():
        basket = form.save()
        messages.success(request, f"Basket “{basket.name}” updated.")
        return redirect(basket_url)
    return render(
        request,
        "basket_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": f"Edit {basket.name}",
            "basket": basket,
            "form": form,
            "cancel_url": basket_url,
        },
    )


def basket_detail(request, pk):
    basket = get_object_or_404(Basket, pk=pk)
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

    available_rows = [row for row in rows if row["available"]]
    cheapest = min(available_rows, key=lambda row: row["total"]) if available_rows else None

    if cheapest is not None:
        for row in available_rows:
            row["is_best"] = row["total"] == cheapest["total"]
    rows.sort(key=lambda row: (not row["available"], row["total"] or 0, row["store_name"]))

    average_display = None
    if available_rows:
        average = sum((row["total"] for row in available_rows), Decimal(0)) / len(available_rows)
        average = average.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        average_display = f"{average:,.0f}"

    editing_items = request.GET.get("tab") == "items"
    requested_store = request.GET.get("store", "")
    selected_row = next(
        (row for row in available_rows if str(row["store"].pk) == requested_store),
        cheapest,
    )

    chart_data = {"labels": [], "values": []}
    selected_store_name = None
    if selected_row is not None:
        selected_row["is_selected"] = True
        selected_store_name = selected_row["store_name"]
        chart_data = {
            "labels": [item.product.name for item in items],
            "values": [float(selected_row["prices"][item.pk]) for item in items],
        }

    return render(
        request,
        "basket_detail.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "basket": basket,
            "items": items,
            "rows": rows,
            "average_display": average_display,
            "available_count": len(available_rows),
            "total_count": len(rows),
            "selected_store_id": selected_row["store"].pk if selected_row else None,
            "selected_store_name": selected_store_name,
            "chart_data": chart_data,
            "editing_items": editing_items,
        },
    )


def basket_item_create(request, basket_id):
    basket = get_object_or_404(Basket, pk=basket_id)
    basket_url = build_basket_detail_url(
        basket.pk,
        tab="items",
        store=request.GET.get("store"),
    )
    form = BasketItemForm(
        request.POST if request.method == "POST" else None,
        basket=basket,
        instance=BasketItem(basket=basket),
    )
    if request.method == "POST" and form.is_valid():
        item = form.save()
        messages.success(request, f"{item.product.name} added to {basket.name}.")
        return redirect(basket_url)
    return render(
        request,
        "basket_item_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "basket": basket,
            "page_title": "Add product",
            "form": form,
            "cancel_url": basket_url,
        },
    )


def basket_item_edit(request, pk):
    item = get_object_or_404(
        BasketItem.objects.select_related("basket", "product"),
        pk=pk,
    )
    basket_url = build_basket_detail_url(
        item.basket_id,
        tab="items",
        store=request.GET.get("store"),
    )
    form = BasketItemQuantityForm(
        request.POST if request.method == "POST" else None,
        instance=item,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, f"Quantity of {item.product.name} updated.")
        return redirect(basket_url)
    return render(
        request,
        "basket_item_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "basket": item.basket,
            "item": item,
            "page_title": "Edit quantity",
            "form": form,
            "cancel_url": basket_url,
        },
    )


@require_POST
def basket_item_delete(request, pk):
    item = get_object_or_404(BasketItem.objects.select_related("product"), pk=pk)
    basket_id = item.basket_id
    name = item.product.name
    item.delete()
    messages.success(request, f"{name} removed from basket.")
    return redirect(
        build_basket_detail_url(basket_id, tab="items", store=request.GET.get("store"))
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
        errors = " ".join(error for field in form.errors.values() for error in field)
        messages.error(request, f"City was not added. {errors}")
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
