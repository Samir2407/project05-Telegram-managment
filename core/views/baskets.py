from urllib.parse import urlencode

from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from ..forms import BasketForm, BasketItemForm, BasketItemQuantityForm
from ..models import Basket, BasketItem
from ..services import get_basket_comparison, matches_search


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
    search = request.GET.get("search", "").strip()
    baskets = Basket.objects.annotate(item_count=Count("items")).order_by("name")
    if search:
        baskets = [basket for basket in baskets if matches_search(search, basket.name)]
    return render(
        request,
        "core/basket_list.html",
        {
            "baskets": baskets,
            "search": search,
            "search_placeholder": _("Search baskets"),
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
            "page_title": _("Edit %(name)s") % {"name": basket.name},
            "basket": basket,
            "form": form,
            "cancel_url": basket_url,
        },
    )


def basket_detail(request, pk):
    basket = get_object_or_404(Basket, pk=pk)
    items, rows, available_rows, cheapest, average_display = get_basket_comparison(basket)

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
            "basket": basket,
            "items": items,
            "rows": rows,
            "average_display": average_display,
            "available_count": len(available_rows),
            "total_count": len(rows),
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
