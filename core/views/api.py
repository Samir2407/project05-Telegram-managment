from django.contrib.auth.decorators import login_not_required
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.views.i18n import set_language as set_language_view

from .. import telegram
from ..widgets import SEARCH_LOOKUPS


@login_not_required
def set_language(request):
    """The language switch must work on the login page too."""
    return set_language_view(request)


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

    if kind == "store" and request.GET.get("active") == "1":
        queryset = queryset.filter(is_active=True)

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
