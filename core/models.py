# `listings`: `id`, &`product_id`, &`store_id`, &`latest_price_seq`, &`latest_promo_seq`, `is_active`, `updated_at`
# `stores`: `id`, `name`, &`city_id`, `address`, `map_url`, `opening_date`, `is_active`, `is_new`
# `products`: `id`, `name_uz`, `name_ru`, &`unit_id`, &`category_id`, &`brand_id`, `description`, `photo`
# `prices`: &`listing_id`, `seq` (compose key), `value`, `recorded_at`
# `promos`: &`listing_id`, `seq` (compose key), `value`, `old_value`, `starts_at`, `ends_at`, `recorded_at`

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone


class City(models.Model):
    name_uz = models.CharField("name (uz)", max_length=120, unique=True)
    name_ru = models.CharField("name (ru)", max_length=120, blank=True)

    def __str__(self):
        return self.name_uz


class Unit(models.Model):
    name_uz = models.CharField("name (uz)", max_length=50, unique=True)
    name_ru = models.CharField("name (ru)", max_length=50, blank=True)
    short_name = models.CharField(max_length=16, blank=True, help_text="e.g. kg, l, pcs")

    def __str__(self):
        return self.short_name or self.name_uz

class Category(models.Model):
    name_uz = models.CharField("name (uz)", max_length=120)
    name_ru = models.CharField("name (ru)", max_length=120, blank=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="children",
    )

    def __str__(self):
        return self.name_uz

class PriceQuerySet(models.QuerySet):
    def current(self):
        return self.filter(seq=F("listing__latest_price_seq"))

class Listing(models.Model):
    product = models.ForeignKey("Product", on_delete=models.CASCADE, related_name="listings")
    store = models.ForeignKey("Store", on_delete=models.CASCADE, related_name="listings")


class Price(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="prices")
    seq = models.PositiveIntegerField()
    value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    recorded_at = models.DateTimeField(default=timezone.now)

    objects = PriceQuerySet.as_manager()


    def __str__(self):
        return f"price #{self.seq} {self.value} (listing {self.listing_id})"


class PromoQuerySet(models.QuerySet):
    def active(self, at=None):
        at = at or timezone.now()
        return self.filter(starts_at__lte=at).filter(
            Q(ends_at__isnull=True) | Q(ends_at__gt=at)
        )

    def latest_recorded(self):
        return self.filter(seq=F("listing__latest_promo_seq"))


class Promo(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="promos")
    seq = models.PositiveIntegerField()
    value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )
    old_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField(null=True, blank=True)
    recorded_at = models.DateTimeField(default=timezone.now)

    objects = PromoQuerySet.as_manager()
