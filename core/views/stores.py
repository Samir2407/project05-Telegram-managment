from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _

from ..forms import StoreForm
from ..models import City, Store


def store_list(request):
    search = request.GET.get("search", "").strip()
    city_id = request.GET.get("city", "")
    cities = City.objects.filter(stores__isnull=False).distinct()
    city = cities.filter(pk=city_id).first() if city_id.isdigit() else None
    stores = Store.objects.select_related("city").order_by("name")
    if search:
        stores = stores.filter(
            Q(name__icontains=search)
            | Q(address__icontains=search)
            | Q(city__name__icontains=search)
        )
    if city is not None:
        stores = stores.filter(city=city)
    return render(
        request,
        "core/store_list.html",
        {
            "stores": stores,
            "cities": cities,
            "city_id": str(city.pk) if city is not None else "",
            "city_label": _("City"),
            "city_all_label": _("All cities"),
            "search": search,
            "search_placeholder": _("Search stores"),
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
            "page_title": _("Edit %(name)s") % {"name": store.name},
            "form": form,
        },
    )
