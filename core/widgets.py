from urllib.parse import urlencode

from django import forms
from django.template.defaultfilters import floatformat
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.safestring import mark_safe

from .models import Brand, Category, City, Product, Store


def _store_label(store):
    return f"{store.name} · {store.city.name}"


def _product_label(product):
    size = floatformat(product.size, "-3")
    return f"{product.name} · {size} {product.get_unit_display()}"


SEARCH_LOOKUPS = {
    "city": {
        "model": City,
        "search": ("name",),
        "label": lambda city: city.name,
    },
    "store": {
        "model": Store,
        "search": ("name", "city__name"),
        "select_related": ("city",),
        "label": _store_label,
    },
    "product": {
        "model": Product,
        "search": ("name",),
        "label": _product_label,
    },
    "category": {
        "model": Category,
        "search": ("name",),
        "label": lambda category: category.name,
    },
    "brand": {
        "model": Brand,
        "search": ("name",),
        "label": lambda brand: brand.name,
    },
}


class SearchSelectMixin:
    """Render a model choice field as a searchable chip list."""

    def __init__(self, *args, params=None, **kwargs):
        self.params = dict(params or {})
        super().__init__(*args, **kwargs)

    @property
    def lookup_kind(self):
        queryset = getattr(self.choices, "queryset", None)
        if queryset is None:
            return None
        kind = queryset.model._meta.model_name
        return kind if kind in SEARCH_LOOKUPS else None

    def _selected_options(self, values, kind):
        if not values:
            return []
        queryset = self.choices.queryset
        related = SEARCH_LOOKUPS[kind].get("select_related")
        if related:
            queryset = queryset.select_related(*related)
        objects = {str(obj.pk): obj for obj in queryset.filter(pk__in=values)}
        label = SEARCH_LOOKUPS[kind]["label"]
        return [
            {"value": value, "label": label(objects[value])}
            for value in values
            if value in objects
        ]

    def render(self, name, value, attrs=None, renderer=None):
        kind = self.lookup_kind
        if kind is None:
            return super().render(name, value, attrs, renderer)

        value = self.format_value(value)
        values = value if isinstance(value, (list, tuple)) else [value]
        values = [str(item) for item in values if item not in (None, "")]

        params = {key: val for key, val in self.params.items() if val not in (None, "")}
        url = reverse("lookup", args=[kind])
        if params:
            url = f"{url}?{urlencode(params)}"

        attrs = attrs or {}
        input_id = attrs.get("id") or f"id_{name}"
        html = render_to_string(
            "core/_search_select.html",
            {
                "name": name,
                "input_id": input_id,
                "list_id": f"{input_id}-suggestions",
                "url": url,
                "multiple": self.allow_multiple_selected,
                "selected": self._selected_options(values, kind),
            },
        )
        return mark_safe(html)


class SearchSelect(SearchSelectMixin, forms.Select):
    pass


class SearchSelectMultiple(SearchSelectMixin, forms.SelectMultiple):
    pass


class PhotoInput(forms.ClearableFileInput):
    template_name = "core/widgets/photo_field.html"

    def __init__(self, attrs=None):
        defaults = {
            "accept": "image/*",
            "class": "photo-field__input",
            "data-photo-input": "true",
        }
        if attrs:
            defaults.update(attrs)
        super().__init__(attrs=defaults)


class SelectWithChevron(forms.Select):
    def render(self, name, value, attrs=None, renderer=None):
        select = super().render(name, value, attrs, renderer)
        html = (
            '<span class="select-control">'
            f"{select}"
            '<svg class="select-control__chevron" viewBox="0 0 24 24" aria-hidden="true">'
            '<path d="M6 9l6 6 6-6"/></svg>'
            "</span>"
        )
        return mark_safe(html)
