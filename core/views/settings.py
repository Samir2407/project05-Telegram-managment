from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from ..forms import BrandForm, CategoryForm, CityForm
from ..models import Brand, Category, City, Product


def _settings_context(**bound_forms):
    return {
        "today": timezone.localdate(),
        "product_count": Product.objects.count(),
        "cities": City.objects.all(),
        "categories": Category.objects.all(),
        "brands": Brand.objects.all(),
        "city_form": bound_forms.get("city_form", CityForm(auto_id="city_%s")),
        "category_form": bound_forms.get("category_form", CategoryForm(auto_id="category_%s")),
        "brand_form": bound_forms.get("brand_form", BrandForm(auto_id="brand_%s")),
    }


def settings(request):
    return render(request, "core/settings.html", _settings_context())


@require_POST
def city_create(request):
    form = CityForm(request.POST, auto_id="city_%s")
    if form.is_valid():
        form.save()
        messages.success(request, _("City added."))
        return redirect("settings")
    errors = " ".join(error for field in form.errors.values() for error in field)
    messages.error(request, _("City was not added. %(errors)s") % {"errors": errors})
    return render(request, "core/settings.html", _settings_context(city_form=form))


@require_POST
def category_create(request):
    form = CategoryForm(request.POST, auto_id="category_%s")
    if form.is_valid():
        form.save()
        messages.success(request, _("Category added."))
        return redirect("settings")
    messages.error(
        request,
        _("Category was not added. A category with that name may already exist."),
    )
    return render(request, "core/settings.html", _settings_context(category_form=form))


@require_POST
def brand_create(request):
    form = BrandForm(request.POST, auto_id="brand_%s")
    if form.is_valid():
        form.save()
        messages.success(request, _("Brand added."))
        return redirect("settings")
    messages.error(
        request,
        _("Brand was not added. A brand with that name may already exist."),
    )
    return render(request, "core/settings.html", _settings_context(brand_form=form))


def city_edit(request, pk):
    city = get_object_or_404(City, pk=pk)
    if request.method == "POST" and "delete" in request.POST:
        name = city.name
        try:
            city.delete()
        except ProtectedError:
            messages.error(
                request,
                _("City “%(name)s” cannot be deleted while a store uses it.")
                % {"name": name},
            )
            return redirect("city_edit", pk=pk)
        messages.success(request, _("City “%(name)s” deleted.") % {"name": name})
        return redirect("settings")
    form = CityForm(request.POST or None, instance=city)
    if request.method == "POST" and form.is_valid():
        city = form.save()
        messages.success(request, _("City “%(name)s” updated.") % {"name": city.name})
        return redirect("settings")
    return render(
        request,
        "core/settings_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Edit %(name)s") % {"name": city.name},
            "form": form,
            "cancel_url": reverse("settings"),
            "submit_label": _("Save city"),
        },
    )


def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk)
    if request.method == "POST" and "delete" in request.POST:
        name = category.name
        try:
            category.delete()
        except ProtectedError:
            messages.error(
                request,
                _("Category “%(name)s” cannot be deleted while a product uses it.")
                % {"name": name},
            )
            return redirect("category_edit", pk=pk)
        messages.success(request, _("Category “%(name)s” deleted.") % {"name": name})
        return redirect("settings")
    form = CategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        category = form.save()
        messages.success(request, _("Category “%(name)s” updated.") % {"name": category.name})
        return redirect("settings")
    return render(
        request,
        "core/settings_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Edit %(name)s") % {"name": category.name},
            "form": form,
            "cancel_url": reverse("settings"),
            "submit_label": _("Save category"),
        },
    )


def brand_edit(request, pk):
    brand = get_object_or_404(Brand, pk=pk)
    if request.method == "POST" and "delete" in request.POST:
        name = brand.name
        try:
            brand.delete()
        except ProtectedError:
            messages.error(
                request,
                _("Brand “%(name)s” cannot be deleted while a product uses it.")
                % {"name": name},
            )
            return redirect("brand_edit", pk=pk)
        messages.success(request, _("Brand “%(name)s” deleted.") % {"name": name})
        return redirect("settings")
    form = BrandForm(request.POST or None, instance=brand)
    if request.method == "POST" and form.is_valid():
        brand = form.save()
        messages.success(request, _("Brand “%(name)s” updated.") % {"name": brand.name})
        return redirect("settings")
    return render(
        request,
        "core/settings_form.html",
        {
            "today": timezone.localdate(),
            "product_count": Product.objects.count(),
            "page_title": _("Edit %(name)s") % {"name": brand.name},
            "form": form,
            "cancel_url": reverse("settings"),
            "submit_label": _("Save brand"),
        },
    )
