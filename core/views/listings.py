from urllib.parse import urlencode

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _

from ..forms import ListingActiveForm, ListingForm, PriceEntryForm
from ..models import Listing, Product
from ..services import record_price_entry, record_promo_entry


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
            "product": listing.product,
            "listing": listing,
            "page_title": _("Edit listing"),
            "form": form,
        },
    )


def price_entry(request):
    initial = {}
    product_id = request.GET.get("product", "")
    store_id = request.GET.get("store", "")
    if product_id.isdigit():
        initial["product"] = product_id
    if store_id.isdigit():
        initial["store"] = store_id
    kind = request.GET.get("kind", "")
    if kind in {"price", "promotion"}:
        initial["kind"] = kind

    form = PriceEntryForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        if data["kind"] == "price":
            listing, reactivated = record_price_entry(
                product=data["product"],
                store=data["store"],
                value=data["value_uzs"],
                starts_at=data["starts_at"],
            )
            message = _("New price recorded for %(store)s.")
        else:
            listing, reactivated = record_promo_entry(
                product=data["product"],
                store=data["store"],
                value=data["promo_value_uzs"],
                old_value=data["promo_old_value_uzs"],
                starts_at=data["promo_starts_at"],
                ends_at=data["promo_ends_at"],
            )
            message = _("Promo recorded for %(store)s.")
        messages.success(request, message % {"store": listing.store.name})
        if reactivated:
            messages.info(
                request,
                _("The listing for %(store)s was reactivated.")
                % {"store": listing.store.name},
            )

        if request.POST.get("action") == "another":
            query = urlencode(
                {"product": data["product"].pk, "store": data["store"].pk, "kind": data["kind"]}
            )
            return redirect(f"{reverse('price_entry')}?{query}")
        return redirect("product_detail", pk=data["product"].pk)

    return render(
        request,
        "core/price_entry.html",
        {
            "page_title": _("Record price"),
            "form": form,
        },
    )
