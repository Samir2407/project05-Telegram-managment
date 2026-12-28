from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _

from ..forms import ListingActiveForm, ListingForm, PriceForm, PromoForm
from ..models import Listing, Product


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
