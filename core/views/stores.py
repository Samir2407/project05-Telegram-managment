from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _

from ..forms import StoreForm
from ..models import Product, Store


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
