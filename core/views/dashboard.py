from datetime import datetime, time, timedelta

from django.db.models import Count, F
from django.db.models.functions import TruncDate
from django.shortcuts import render
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.translation import gettext as _

from ..generators import GeneratorKind
from ..models import City, Post, Price, Product, Promo, Rubric, Store
from ..services import latest_active_promo


def dashboard(request):
    today = timezone.localdate()
    now = timezone.now()

    active_stores = Store.objects.filter(is_active=True)
    latest_promos = Promo.objects.filter(
        listing__is_active=True,
        listing__store__is_active=True,
        listing__latest_promo_seq=F("seq"),
    )
    active_promos = [
        active
        for promo in latest_promos
        if (active := latest_active_promo(promo, now)) is not None
    ]
    ending_soon_limit = now + timedelta(hours=48)
    promo_stats = {
        "total": len(active_promos),
        "ending_soon": sum(
            1
            for promo in active_promos
            if promo.ends_at is not None and promo.ends_at <= ending_soon_limit
        ),
    }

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
            "today_label": date_format(today, "l, j M Y"),
            "product_count": product_count,
            "store_count": active_stores.count(),
            "city_count": City.objects.filter(stores__is_active=True).distinct().count(),
            "category_count": Product.objects.values("category_id").distinct().count(),
            "promo_count": promo_stats["total"],
            "ending_soon": promo_stats["ending_soon"],
            "quick_actions": {
                "promotions": {
                    "kind": GeneratorKind.PROMOTION.value,
                    "color": Rubric.PROMO.color_token,
                },
                "prices": {
                    "kind": GeneratorKind.PRICE.value,
                    "color": Rubric.PRICE.color_token,
                },
                "basket": {
                    "kind": GeneratorKind.BASKET.value,
                    "color": Rubric.COMPARE.color_token,
                },
                "news": {
                    "kind": GeneratorKind.NEW_STORE.value,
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
