from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
from django.db.models import Count, F, ProtectedError, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_GET, require_POST
from django.views.i18n import set_language as set_language_view

from . import telegram
from .forms import (
    BasketForm,
    BasketItemForm,
    BasketItemQuantityForm,
    BrandForm,
    CategoryForm,
    CityForm,
    ListingActiveForm,
    ListingForm,
    PostForm,
    PriceForm,
    ProductForm,
    PromoForm,
    ScheduleForm,
    StoreForm,
)
from .models import (
    Basket,
    BasketItem,
    Brand,
    Category,
    City,
    Listing,
    Post,
    Price,
    Product,
    Promo,
    Rubric,
    Store,
)
from .services import get_active_promos, get_latest_prices, resolve_current_price
from .widgets import SEARCH_LOOKUPS


@login_not_required
def set_language(request):
    """The language switch must work on the login page too."""
    return set_language_view(request)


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
        "labels": [date_format(day, "D") for day in week_days],
        "values": [per_day.get(day, 0) for day in week_days],
    }

    month_labels = []
    month_values = []
    for index in range(4):
        bucket_start = first_day + timedelta(days=7 * index)
        month_labels.append(f"{date_format(bucket_start, 'M')} {bucket_start.day}")
        month_values.append(
            sum(per_day.get(bucket_start + timedelta(days=offset), 0) for offset in range(7))
        )

    product_count = Product.objects.count()

    rubric_counts = {
        row["rubric"]: row["total"]
        for row in Post.objects.filter(
            status=Post.Status.PUBLISHED,
            published_at__gte=now - timedelta(days=30),
        )
        .exclude(rubric="")
        .values("rubric")
        .annotate(total=Count("id"))
    }
    rubric_chart = {"labels": [], "values": [], "colors": [], "unit": _("posts")}
    for rubric in Rubric:
        total = rubric_counts.get(rubric.value, 0)
        if total:
            rubric_chart["labels"].append(str(rubric.label))
            rubric_chart["values"].append(total)
            rubric_chart["colors"].append(rubric.color_token)

    up_next = [
        *Post.objects.filter(status=Post.Status.FAILED).order_by("-scheduled_at", "-pk"),
        *Post.objects.filter(
            status=Post.Status.SCHEDULED, scheduled_at__gt=now
        ).order_by("scheduled_at", "pk"),
    ]

    return render(
        request,
        "core/dashboard.html",
        {
            "today": today,
            "today_label": date_format(today, "l, j M Y"),
            "product_count": product_count,
            "store_count": active_stores.count(),
            "city_count": City.objects.filter(stores__is_active=True).distinct().count(),
            "category_count": Product.objects.values("category_id").distinct().count(),
            "promo_count": promo_stats["total"],
            "ending_soon": promo_stats["ending_soon"],
            "quick_actions": {
                "promotions": {
                    "rubric": Rubric.PROMO.value,
                    "color": Rubric.PROMO.color_token,
                },
                "prices": {
                    "rubric": Rubric.PRICE.value,
                    "color": Rubric.PRICE.color_token,
                },
                "basket": {
                    "rubric": Rubric.COMPARE.value,
                    "color": Rubric.COMPARE.color_token,
                },
                "news": {
                    "rubric": Rubric.NEWS.value,
                    "color": Rubric.NEWS.color_token,
                },
            },
            "up_next": up_next,
            "chart_data": {
                "initialPeriod": "week",
                "unit": _("entries"),
                "periods": {
                    "week": week,
                    "month": {"labels": month_labels, "values": month_values},
                },
                "rubrics": rubric_chart,
            },
        },
    )


@require_GET
def channel_audience(request):
    return JsonResponse({"count": telegram.get_subscriber_count()})


@require_GET
def lookup(request, kind):
    config = SEARCH_LOOKUPS.get(kind)
    if config is None:
        return JsonResponse({"results": []}, status=404)

    queryset = config["model"].objects.all()
    related = config.get("select_related")
    if related:
        queryset = queryset.select_related(*related)

    product_id = request.GET.get("product") or ""
    if kind == "store" and product_id.isdigit():
        queryset = queryset.exclude(listings__product_id=product_id)

    basket_id = request.GET.get("basket") or ""
    if kind == "product" and basket_id.isdigit():
        queryset = queryset.exclude(basket_items__basket_id=basket_id)

    query = request.GET.get("q", "").strip()
    if query:
        condition = Q()
        for field in config["search"]:
            condition |= Q(**{f"{field}__icontains": query})
        queryset = queryset.filter(condition)

    results = [
        {"id": str(obj.pk), "label": config["label"](obj)}
        for obj in queryset[:20]
    ]
    return JsonResponse({"results": results})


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
        "core/basket_list.html",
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
        messages.success(request, _("Basket “%(name)s” added.") % {"name": basket.name})
        return redirect(reverse("basket_detail", args=[basket.pk]) + "?tab=items")
    return render(
        request,
        "core/basket_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Add basket"),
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
        messages.success(request, _("Basket “%(name)s” updated.") % {"name": basket.name})
        return redirect(basket_url)
    return render(
        request,
        "core/basket_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Edit %(name)s") % {"name": basket.name},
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
        "core/basket_detail.html",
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
        messages.success(
            request,
            _("%(product)s added to %(basket)s.")
            % {"product": item.product.name, "basket": basket.name},
        )
        return redirect(basket_url)
    return render(
        request,
        "core/basket_item_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "basket": basket,
            "page_title": _("Add product"),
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
        messages.success(
            request,
            _("Quantity of %(product)s updated.") % {"product": item.product.name},
        )
        return redirect(basket_url)
    return render(
        request,
        "core/basket_item_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "basket": item.basket,
            "item": item,
            "page_title": _("Edit quantity"),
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
    messages.success(request, _("%(product)s removed from basket.") % {"product": name})
    return redirect(
        build_basket_detail_url(basket_id, tab="items", store=request.GET.get("store"))
    )


def _settings_context(**bound_forms):
    return {
        "today": timezone.localdate(),
        "product_count": Product.objects.count(),
        "cities": City.objects.all(),
        "categories": Category.objects.all(),
        "brands": Brand.objects.all(),
        "city_form": bound_forms.get("city_form", CityForm(auto_id="city_%s")),
        "category_form": bound_forms.get("category_form", CategoryForm(auto_id="category_%s")),
        "brand_form": bound_forms.get("brand_form", BrandForm(auto_id="brand_%s")),
    }


def settings(request):
    return render(request, "core/settings.html", _settings_context())


@require_POST
def city_create(request):
    form = CityForm(request.POST, auto_id="city_%s")
    if form.is_valid():
        form.save()
        messages.success(request, _("City added."))
        return redirect("settings")
    errors = " ".join(error for field in form.errors.values() for error in field)
    messages.error(request, _("City was not added. %(errors)s") % {"errors": errors})
    return render(request, "core/settings.html", _settings_context(city_form=form))


@require_POST
def category_create(request):
    form = CategoryForm(request.POST, auto_id="category_%s")
    if form.is_valid():
        form.save()
        messages.success(request, _("Category added."))
        return redirect("settings")
    messages.error(
        request,
        _("Category was not added. A category with that name may already exist."),
    )
    return render(request, "core/settings.html", _settings_context(category_form=form))


@require_POST
def brand_create(request):
    form = BrandForm(request.POST, auto_id="brand_%s")
    if form.is_valid():
        form.save()
        messages.success(request, _("Brand added."))
        return redirect("settings")
    messages.error(
        request,
        _("Brand was not added. A brand with that name may already exist."),
    )
    return render(request, "core/settings.html", _settings_context(brand_form=form))


def city_edit(request, pk):
    city = get_object_or_404(City, pk=pk)
    if request.method == "POST" and "delete" in request.POST:
        name = city.name
        try:
            city.delete()
        except ProtectedError:
            messages.error(
                request,
                _("City “%(name)s” cannot be deleted while a store uses it.")
                % {"name": name},
            )
            return redirect("city_edit", pk=pk)
        messages.success(request, _("City “%(name)s” deleted.") % {"name": name})
        return redirect("settings")
    form = CityForm(request.POST or None, instance=city)
    if request.method == "POST" and form.is_valid():
        city = form.save()
        messages.success(request, _("City “%(name)s” updated.") % {"name": city.name})
        return redirect("settings")
    return render(
        request,
        "core/settings_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Edit %(name)s") % {"name": city.name},
            "form": form,
            "cancel_url": reverse("settings"),
            "submit_label": _("Save city"),
        },
    )


def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == "POST" and "delete" in request.POST:
        name = category.name
        try:
            category.delete()
        except ProtectedError:
            messages.error(
                request,
                _("Category “%(name)s” cannot be deleted while a product uses it.")
                % {"name": name},
            )
            return redirect("category_edit", pk=pk)
        messages.success(request, _("Category “%(name)s” deleted.") % {"name": name})
        return redirect("settings")
    form = CategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        category = form.save()
        messages.success(request, _("Category “%(name)s” updated.") % {"name": category.name})
        return redirect("settings")
    return render(
        request,
        "core/settings_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Edit %(name)s") % {"name": category.name},
            "form": form,
            "cancel_url": reverse("settings"),
            "submit_label": _("Save category"),
        },
    )


def brand_edit(request, pk):
    brand = get_object_or_404(Brand, pk=pk)
    if request.method == "POST" and "delete" in request.POST:
        name = brand.name
        try:
            brand.delete()
        except ProtectedError:
            messages.error(
                request,
                _("Brand “%(name)s” cannot be deleted while a product uses it.")
                % {"name": name},
            )
            return redirect("brand_edit", pk=pk)
        messages.success(request, _("Brand “%(name)s” deleted.") % {"name": name})
        return redirect("settings")
    form = BrandForm(request.POST or None, instance=brand)
    if request.method == "POST" and form.is_valid():
        brand = form.save()
        messages.success(request, _("Brand “%(name)s” updated.") % {"name": brand.name})
        return redirect("settings")
    return render(
        request,
        "core/settings_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Edit %(name)s") % {"name": brand.name},
            "form": form,
            "cancel_url": reverse("settings"),
            "submit_label": _("Save brand"),
        },
    )


def store_list(request):
    return render(
        request,
        "core/store_list.html",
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
        messages.success(request, _("Store “%(name)s” added.") % {"name": store.name})
        return redirect("store_list")
    return render(
        request,
        "core/store_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Add store"),
            "form": form,
        },
    )


def store_edit(request, pk):
    store = get_object_or_404(Store, pk=pk)
    form = StoreForm(request.POST or None, instance=store)
    if request.method == "POST" and form.is_valid():
        store = form.save()
        messages.success(request, _("Store “%(name)s” updated.") % {"name": store.name})
        return redirect("store_list")
    return render(
        request,
        "core/store_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Edit %(name)s") % {"name": store.name},
            "form": form,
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


def listing_create(request, product_id):
    product = get_object_or_404(Product, pk=product_id)
    form = ListingForm(
        request.POST or None,
        product=product,
        instance=Listing(product=product),
    )
    if request.method == "POST" and form.is_valid():
        listing = form.save()
        messages.success(
            request,
            _("%(product)s is now listed at %(store)s.")
            % {"product": product.name, "store": listing.store.name},
        )
        return redirect("product_detail", pk=product.pk)
    return render(
        request,
        "core/listing_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "product": product,
            "page_title": _("Add store"),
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
        messages.success(
            request,
            _("Listing for %(store)s updated.") % {"store": listing.store.name},
        )
        return redirect("product_detail", pk=listing.product_id)
    return render(
        request,
        "core/listing_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "product": listing.product,
            "listing": listing,
            "page_title": _("Edit listing"),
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
        messages.success(
            request,
            _("New price recorded for %(store)s.") % {"store": listing.store.name},
        )
        return redirect("product_detail", pk=listing.product_id)
    return render(
        request,
        "core/price_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "product": listing.product,
            "listing": listing,
            "page_title": _("Record price"),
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
        messages.success(
            request,
            _("Promo recorded for %(store)s.") % {"store": listing.store.name},
        )
        return redirect("product_detail", pk=listing.product_id)
    return render(
        request,
        "core/promo_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "product": listing.product,
            "listing": listing,
            "page_title": _("Record promo"),
            "form": form,
        },
    )


POST_STATUS_FILTERS = [
    (Post.Status.DRAFT, gettext_lazy("Drafts")),
    (Post.Status.SCHEDULED, gettext_lazy("Scheduled")),
    (Post.Status.FAILED, gettext_lazy("Failed")),
    (Post.Status.PUBLISHED, gettext_lazy("Published")),
]
EDITABLE_POST_STATUSES = {
    Post.Status.DRAFT,
    Post.Status.SCHEDULED,
    Post.Status.FAILED,
}


def post_problem(post):
    """Why this post cannot be sent yet, or None when it is ready."""
    if not post.rubric:
        return _("Choose a rubric.")
    if not post.text.strip() and not post.photo:
        return _("Add text or a photo.")
    length = telegram.check_length(post.text, telegram.hashtags(post), bool(post.photo))
    if length:
        return _("The post is too long for Telegram: %(length)s.") % {"length": length}
    return None


def build_post_detail_url(post, tab):
    return reverse("post_detail", args=[post.pk]) + f"?tab={tab}"


def preview_context(post):
    preview_ready = bool(post.rubric) and bool(post.text.strip() or post.photo)
    return {
        "post": post,
        "preview_ready": preview_ready,
        "preview_html": telegram.render(post) if preview_ready else "",
    }


def render_post_page(request, post, form, schedule_form, tab):
    editable = post.status in EDITABLE_POST_STATUSES
    if not editable:
        tab = "preview"
    context = {
        "today": timezone.localdate(),
        "product_count": Product.objects.count(),
        "form": form,
        "schedule_form": schedule_form,
        "active_tab": tab,
        "editable": editable,
    }
    context.update(preview_context(post))
    return render(request, "core/post_detail.html", context)


def post_list(request):
    status = request.GET.get("status", "")
    if status not in dict(POST_STATUS_FILTERS):
        status = ""

    posts = Post.objects.annotate(city_count=Count("cities"))
    if status:
        posts = posts.filter(status=status)

    return render(
        request,
        "core/post_list.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "posts": posts,
            "status": status,
            "status_filters": POST_STATUS_FILTERS,
            "empty_message": _("No posts yet.") if not status else _("No posts match this filter."),
        },
    )


@require_POST
def post_create(request):
    rubric = request.POST.get("rubric", "")
    if rubric not in Rubric.values:
        rubric = ""
    post = Post.objects.create(rubric=rubric, text="")
    return redirect("post_detail", pk=post.pk)


def post_detail(request, pk):
    post = get_object_or_404(Post, pk=pk)
    editable = post.status in EDITABLE_POST_STATUSES
    tab = request.GET.get("tab", "text")
    if tab not in ("text", "preview"):
        tab = "text"
    if not editable:
        tab = "preview"

    form = PostForm(instance=post)
    schedule_form = ScheduleForm(initial={"scheduled_at": post.scheduled_at})

    if request.method == "POST":
        action = request.POST.get("action", "")
        is_fetch = request.headers.get("X-Requested-With") == "XMLHttpRequest"

        if action == "delete_draft":
            if post.status == Post.Status.DRAFT:
                post.delete()
                messages.success(request, _("Draft deleted."))
            else:
                messages.error(request, _("Only drafts can be deleted."))
            return redirect("post_list")

        if action == "comments_off":
            if post.status != Post.Status.PUBLISHED or not post.comments_enabled:
                messages.error(request, _("Comments cannot be changed for this post."))
                return redirect(build_post_detail_url(post, tab))
            try:
                telegram.remove_comments(post)
            except Exception as error:
                messages.error(
                    request, _("Comments were not turned off: %(error)s") % {"error": error}
                )
            else:
                messages.success(request, _("Comments turned off."))
            return redirect(build_post_detail_url(post, tab))

        if not editable:
            if action in ("edit", "preview"):
                return redirect(build_post_detail_url(post, "preview"))
            messages.error(request, _("This post is read-only."))
            return redirect(build_post_detail_url(post, "preview"))

        form = PostForm(request.POST, request.FILES, instance=post)
        if not form.is_valid():
            if is_fetch:
                return HttpResponse(status=400)
            post = Post.objects.get(pk=pk)
            return render_post_page(request, post, form, schedule_form, "text")

        post = form.save()

        if action == "":
            if is_fetch:
                return render(request, "core/_post_preview.html", preview_context(post))
            return redirect(build_post_detail_url(post, tab))

        if action == "edit":
            return redirect(build_post_detail_url(post, "text"))

        if action == "preview":
            return redirect(build_post_detail_url(post, "preview"))

        if action == "send_test":
            problem = post_problem(post)
            if problem:
                messages.error(request, problem)
                return redirect(build_post_detail_url(post, tab))
            try:
                telegram.send_preview_to_operator(post)
            except Exception as error:
                messages.error(
                    request, _("Could not send the test: %(error)s") % {"error": error}
                )
            else:
                messages.success(request, _("Test post sent to your Telegram."))
            return redirect(build_post_detail_url(post, tab))

        if action == "schedule":
            problem = post_problem(post)
            if problem:
                messages.error(request, problem)
                return redirect(build_post_detail_url(post, tab))
            schedule_form = ScheduleForm(request.POST)
            if not schedule_form.is_valid():
                errors = schedule_form.errors.get("scheduled_at", [])
                messages.error(
                    request,
                    errors[0]
                    if errors
                    else _("Choose a date and time to schedule the post."),
                )
                return redirect(build_post_detail_url(post, tab))
            scheduled_at = schedule_form.cleaned_data.get("scheduled_at")
            if scheduled_at is None:
                messages.error(request, _("Choose a date and time to schedule the post."))
                return redirect(build_post_detail_url(post, tab))
            post.status = Post.Status.SCHEDULED
            post.scheduled_at = scheduled_at
            post.error = ""
            post.save(update_fields=["status", "scheduled_at", "error"])
            messages.success(
                request,
                _("Post scheduled for %(when)s.")
                % {"when": date_format(timezone.localtime(scheduled_at), "j M Y, H:i")},
            )
            return redirect(build_post_detail_url(post, tab))

        if action == "send_now":
            problem = post_problem(post)
            if problem:
                messages.error(request, problem)
                return redirect(build_post_detail_url(post, tab))
            post.status = Post.Status.SCHEDULED
            post.scheduled_at = timezone.now()
            post.error = ""
            post.save(update_fields=["status", "scheduled_at", "error"])
            messages.success(request, _("Post queued for immediate sending."))
            return redirect(build_post_detail_url(post, tab))

        if action == "move_to_draft":
            if post.status != Post.Status.SCHEDULED:
                messages.error(request, _("Only scheduled posts can be moved to drafts."))
            else:
                post.status = Post.Status.DRAFT
                post.scheduled_at = None
                post.error = ""
                post.save(update_fields=["status", "scheduled_at", "error"])
                messages.success(request, _("Post moved to drafts."))
            return redirect(build_post_detail_url(post, tab))

        messages.error(request, _("Unknown action."))
        return redirect(build_post_detail_url(post, tab))

    return render_post_page(request, post, form, schedule_form, tab)
