from datetime import timedelta

from django.db.models import Count, F, Q
from django.db.models.functions import TruncDate
from django.shortcuts import render
from django.utils import timezone

from .models import City, Price, Product, Promo, Store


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
    ending_soon = active_promos.filter(
        ends_at__isnull=False,
        ends_at__lte=now + timedelta(hours=48),
    ).count()

    first_day = today - timedelta(days=27)
    per_day = {
        row["day"]: row["total"]
        for row in Price.objects.filter(recorded_at__date__gte=first_day)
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
            sum(
                per_day.get(bucket_start + timedelta(days=offset), 0)
                for offset in range(7)
            )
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
            "promo_count": active_promos.count(),
            "ending_soon": ending_soon,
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

