# `listings`: `id`, &`product_id`, &`store_id`, &`latest_price_seq`, &`latest_promo_seq`, `is_active`, `updated_at`
# `stores`: `id`, `name`, &`city_id`, `address`, `map_url`, `opening_date`, `is_active`, `is_new`
# `products`: `id`, `name_uz`, `name_ru`, &`unit_id`, &`category_id`, &`brand_id`, `description`, `photo`
# `prices`: &`listing_id`, `seq` (compose key), `value`, `recorded_at`
# `promos`: &`listing_id`, `seq` (compose key), `value`, `old_value`, `starts_at`, `ends_at`, `recorded_at`

from django.db import models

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