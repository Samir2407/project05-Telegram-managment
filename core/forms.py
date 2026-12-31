from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .generators import DEFAULT_LIMIT, RANKED_KINDS, GeneratorKind
from .models import (
    Basket,
    BasketItem,
    Brand,
    Category,
    City,
    Language,
    Listing,
    Post,
    Product,
    Rubric,
    Store,
)
from .telegram import check_hashtag
from .widgets import PhotoInput, SearchSelect, SearchSelectMultiple, SelectWithChevron


class BasketForm(forms.ModelForm):
    class Meta:
        model = Basket
        fields = ["name"]


class BasketItemForm(forms.ModelForm):
    class Meta:
        model = BasketItem
        fields = ["product", "quantity"]
        widgets = {
            "product": SearchSelect(),
            "quantity": forms.NumberInput(attrs={"min": 1}),
        }

    def __init__(self, *args, basket=None, **kwargs):
        super().__init__(*args, **kwargs)
        if basket is not None:
            added = BasketItem.objects.filter(basket=basket).values_list("product_id", flat=True)
            self.fields["product"].queryset = Product.objects.exclude(pk__in=added).order_by("name")
            self.fields["product"].widget.params = {"basket": basket.pk}


class BasketItemQuantityForm(forms.ModelForm):
    class Meta:
        model = BasketItem
        fields = ["quantity"]
        widgets = {
            "quantity": forms.NumberInput(attrs={"min": 1}),
        }


class CityForm(forms.ModelForm):
    class Meta:
        model = City
        fields = ["name", "hashtag"]
        widgets = {
            "name": forms.TextInput(
                attrs={"placeholder": _("New city"), "aria-label": _("City name")}
            ),
            "hashtag": forms.TextInput(
                attrs={"placeholder": "#citytag", "aria-label": _("City hashtag")}
            ),
        }

    def clean_hashtag(self):
        hashtag = self.cleaned_data["hashtag"]
        if error := check_hashtag(hashtag):
            raise forms.ValidationError(error)
        return hashtag


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(
                attrs={"placeholder": _("New category"), "aria-label": _("Category name")}
            ),
        }


class BrandForm(forms.ModelForm):
    class Meta:
        model = Brand
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(
                attrs={"placeholder": _("New brand"), "aria-label": _("Brand name")}
            ),
        }


class StoreForm(forms.ModelForm):
    class Meta:
        model = Store
        fields = ["name", "city", "address", "map_url", "opening_date", "is_active", "is_new"]
        widgets = {
            "city": SelectWithChevron(),
            "opening_date": forms.DateInput(attrs={"type": "date"}),
        }


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "name_ru", "category", "brand", "size", "unit", "description", "photo"]
        widgets = {
            "category": SelectWithChevron(),
            "brand": SelectWithChevron(),
            "unit": SelectWithChevron(),
            "description": forms.Textarea(attrs={"rows": 3}),
            "photo": PhotoInput(),
        }


class ListingForm(forms.ModelForm):
    class Meta:
        model = Listing
        fields = ["store", "is_active"]
        widgets = {"store": SearchSelect()}

    def __init__(self, *args, product=None, **kwargs):
        super().__init__(*args, **kwargs)
        if product is not None:
            listed = Listing.objects.filter(product=product).values_list("store_id", flat=True)
            self.fields["store"].queryset = Store.objects.exclude(pk__in=listed).order_by("name")
            self.fields["store"].widget.params = {"product": product.pk}


class ListingActiveForm(forms.ModelForm):
    class Meta:
        model = Listing
        fields = ["is_active"]


class PriceForm(forms.Form):
    value_uzs = forms.DecimalField(
        label=_("New price (UZS)"),
        max_digits=16,
        decimal_places=2,
        min_value=0,
    )
    starts_at = forms.DateField(
        label=_("Starts at"),
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={"type": "date"}),
    )


class PromoForm(forms.Form):
    value_uzs = forms.DecimalField(
        label=_("Promo price (UZS)"),
        max_digits=16,
        decimal_places=2,
        min_value=0,
    )
    old_value_uzs = forms.DecimalField(
        label=_("Old price (UZS)"),
        max_digits=16,
        decimal_places=2,
        min_value=0,
        required=False,
    )
    starts_at = forms.DateTimeField(
        label=_("Starts at"),
        initial=timezone.now,
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"],
    )
    ends_at = forms.DateTimeField(
        label=_("Ends at"),
        required=False,
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"],
    )

    def clean(self):
        cleaned_data = super().clean()
        starts_at = cleaned_data.get("starts_at")
        ends_at = cleaned_data.get("ends_at")
        if starts_at and ends_at and ends_at <= starts_at:
            self.add_error("ends_at", _("End time must be after start time."))
        return cleaned_data


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = [
            "rubric",
            "language",
            "text",
            "photo",
            "cities",
            "stores",
            "products",
            "extra_hashtags",
            "comments_enabled",
        ]
        widgets = {
            "rubric": SelectWithChevron(),
            "language": SelectWithChevron(),
            "text": forms.Textarea(
                attrs={"rows": 12, "placeholder": _("Write the post...")}
            ),
            "photo": PhotoInput(),
            "cities": SearchSelectMultiple(),
            "stores": SearchSelectMultiple(),
            "products": SearchSelectMultiple(),
            "extra_hashtags": forms.TextInput(attrs={"placeholder": "#qoqon #deals"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["rubric"].choices = [("", _("Choose a rubric")), *Rubric.choices]


class GeneratorForm(forms.Form):
    kind = forms.ChoiceField(choices=GeneratorKind.choices, widget=forms.HiddenInput)
    language = forms.ChoiceField(choices=Language.choices, label=_("Language"))
    limit = forms.IntegerField(
        label=_("Show top N"),
        min_value=1,
        initial=DEFAULT_LIMIT,
        required=False,
    )
    product = forms.ModelChoiceField(
        queryset=Product.objects.all(),
        label=_("Product"),
        required=False,
        widget=SearchSelect(),
    )
    basket = forms.ModelChoiceField(
        queryset=Basket.objects.all(),
        label=_("Basket"),
        required=False,
        widget=SelectWithChevron(),
    )
    city = forms.ModelChoiceField(
        queryset=City.objects.all(),
        label=_("City"),
        required=False,
        widget=SelectWithChevron(),
    )
    store = forms.ModelChoiceField(
        queryset=Store.objects.filter(is_new=True),
        label=_("Store"),
        required=False,
        widget=SelectWithChevron(),
    )
    promotion_source = forms.ChoiceField(
        label=_("City or store"),
        required=False,
        widget=SelectWithChevron(),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        kind = self.data.get("kind", "") if self.is_bound else self.initial.get("kind", "")

        self.fields["store"].queryset = Store.objects.filter(is_new=True).select_related(
            "city"
        )
        self.fields["store"].empty_label = _("Choose a store marked as new")
        self.fields["promotion_source"].choices = [
            (
                _("Cities"),
                [(f"city:{city.pk}", city.name) for city in City.objects.all()],
            ),
            (
                _("Stores"),
                [
                    (f"store:{store.pk}", f"{store.name} · {store.city.name}")
                    for store in Store.objects.select_related("city")
                ],
            ),
        ]

        self.fields["product"].required = kind == GeneratorKind.PRICE
        self.fields["basket"].required = kind == GeneratorKind.BASKET
        self.fields["city"].required = kind == GeneratorKind.BASKET
        self.fields["store"].required = kind == GeneratorKind.NEW_STORE
        self.fields["promotion_source"].required = kind == GeneratorKind.PROMOTION
        self.fields["limit"].required = kind in RANKED_KINDS


class ScheduleForm(forms.Form):
    scheduled_at = forms.DateTimeField(
        label=_("Publish at"),
        required=False,
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
    )

    def clean_scheduled_at(self):
        scheduled_at = self.cleaned_data.get("scheduled_at")
        if scheduled_at and scheduled_at <= timezone.now():
            raise forms.ValidationError(_("Choose a time in the future."))
        return scheduled_at


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": _(
            "Please enter a correct username and password. "
            "Note that both fields may be case-sensitive."
        ),
        "inactive": _("This account is inactive."),
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = _("Username")
        self.fields["password"].label = _("Password")
        for field in self.fields.values():
            field.error_messages["required"] = _("This field is required.")
