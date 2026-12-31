from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _

from ..forms import StoreForm
from ..generators import GeneratorKind
from ..models import City, Store
from ..services import matches_search


def store_list(request):
    search = request.GET.get("search", "").strip()
    city_id = request.GET.get("city", "")
    cities = City.objects.filter(stores__isnull=False).distinct()
    city = cities.filter(pk=city_id).first() if city_id.isdigit() else None
    stores = Store.objects.select_related("city").order_by("name")
    if search:
        stores = [
            store
            for store in stores
            if matches_search(search, store.name, store.address, store.city.name)
        ]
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
    generator_actions = [
        {
            "url": (
                f"{reverse('post_generate')}?type={GeneratorKind.PROMOTION.value}"
                f"&store={store.pk}"
            ),
            "label": _("Generate promotions post"),
        }
    ]
    if store.is_new:
        generator_actions.append(
            {
                "url": (
                    f"{reverse('post_generate')}?type={GeneratorKind.NEW_STORE.value}"
                    f"&store={store.pk}"
                ),
                "label": _("Generate opening post"),
            }
        )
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
            "extra_actions": generator_actions,
        },
    )
