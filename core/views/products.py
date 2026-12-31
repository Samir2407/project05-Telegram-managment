from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _

from ..forms import ProductForm
from ..models import Category, Product
from ..services import get_price_chart_data, get_product_comparison, matches_search


def product_list(request):
    search = request.GET.get("search", "").strip()
    category_id = request.GET.get("category", "")
    categories = Category.objects.filter(products__isnull=False).distinct()
    category = (
        categories.filter(pk=category_id).first() if category_id.isdigit() else None
    )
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
        products = [
            product
            for product in products
            if matches_search(
                search,
                product.name,
                product.name_ru,
                product.brand.name if product.brand else "",
                product.category.name,
            )
        ]
    if category is not None:
        products = products.filter(category=category)

    return render(
        request,
        "core/product_list.html",
        {
            "products": products,
            "search": search,
            "categories": categories,
            "category_id": str(category.pk) if category is not None else "",
            "category_label": _("Category"),
            "category_all_label": _("All categories"),
            "search_placeholder": _("Search products"),
        },
    )


def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.select_related("category", "brand"),
        pk=pk,
    )
    today = timezone.localdate()
    active_listings, rows, available_rows, cheapest, average_display = (
        get_product_comparison(product)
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
    selected_store_name = (
        f"{selected_listing.store.name} · {selected_listing.store.city.name}"
        if selected_listing is not None
        else None
    )
    chart_data = (
        get_price_chart_data(selected_listing, today, days)
        if selected_listing is not None
        else {"labels": [], "values": []}
    )

    return render(
        request,
        "core/product_detail.html",
        {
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
    form = ProductForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, _("Product “%(name)s” added.") % {"name": product.name})
        return redirect("product_detail", pk=product.pk)
    return render(
        request,
        "core/product_form.html",
        {
            "page_title": _("Add product"),
            "form": form,
        },
    )


def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, _("Product “%(name)s” updated.") % {"name": product.name})
        return redirect("product_detail", pk=product.pk)
    return render(
        request,
        "core/product_form.html",
        {
            "page_title": _("Edit %(name)s") % {"name": product.name},
            "product": product,
            "form": form,
        },
    )
