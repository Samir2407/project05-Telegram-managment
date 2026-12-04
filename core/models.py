# `listings`: `id`, &`product_id`, &`store_id`, &`latest_price_seq`, &`latest_promo_seq`, `is_active`, `updated_at`
# `stores`: `id`, `name`, &`city_id`, `address`, `map_url`, `opening_date`, `is_active`, `is_new`
# `products`: `id`, `name_uz`, `name_ru`, &`unit_id`, &`category_id`, &`brand_id`, `description`, `photo`
# `prices`: &`listing_id`, `seq` (compose key), `value`, `recorded_at`
# `promos`: &`listing_id`, `seq` (compose key), `value`, `old_value`, `starts_at`, `ends_at`, `recorded_at`

# from decimal import Decimal

# from django.core.validators import MinValueValidator
from django.db import models, transaction
# from django.db.models import F, Q
# from django.utils import timezone


class City(models.Model):
    name_uz = models.CharField("name (uz)", max_length=120, unique=True)
    name_ru = models.CharField("name (ru)", max_length=120, blank=True)

    def __str__(self):
        return self.name_uz

