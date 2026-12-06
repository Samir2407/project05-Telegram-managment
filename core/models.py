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
    name = models.CharField("name", max_length=128, unique=True)

    class Meta:
        verbose_name_plural = "cities"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Unit(models.TextChoices):
    KG = "kg", "kg"
    L = "l", "l"
    PCS = "pcs", "pcs"


class Category(models.Model):
    name = models.CharField("name", max_length=128, unique=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Brand(models.Model):
    name = models.CharField("name", max_length=128, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField("name", max_length=200)
    size = models.DecimalField(max_digits=16, decimal_places=3)
    unit = models.CharField("unit", max_length=8, choices=Unit.choices)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
    )
    brand = models.ForeignKey(
        Brand,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="products",
    )
    description = models.TextField(blank=True)
    photo = models.ImageField(upload_to="products/", blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "brand", "unit", "size"],
                condition=models.Q(brand__isnull=False),
                name="uniq_product_name_branded",
            ),
            # in case of unbranded products, we use a different constraint:
            models.UniqueConstraint(
                fields=["name", "unit", "size"],
                condition=models.Q(brand__isnull=True),
                name="uniq_product_name_unbranded",
            ),
        ]

    def __str__(self):
        return self.name


class Store(models.Model):
    name = models.CharField("name", max_length=128)
    city = models.ForeignKey(City, on_delete=models.PROTECT, related_name="stores")
    address = models.CharField("address", max_length=512, blank=True)
    map_url = models.URLField("map url", max_length=512, blank=True)
    opening_date = models.DateField("opening date", null=True, blank=True)
    is_active = models.BooleanField("is active", default=True)
    is_new = models.BooleanField("is new", default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Listing(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="listings")
    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="listings")

    # pointers (integers) to the latest price and promo rows
    # editable=False means they won't show up in the admin form
    latest_price_seq = models.PositiveIntegerField(null=True, blank=True, editable=False)
    latest_promo_seq = models.PositiveIntegerField(null=True, blank=True, editable=False)

    is_active = models.BooleanField("is active", default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product", "store"],
                name="unique_listing_product_store",
            ),
        ]

    def __str__(self):
        return self.product.name + " from " + self.store.name

    # Record a new price for this listing, and update the pointer to the latest price.
    def record_price(self, value):
        # We use a transaction.atomic() block to ensure safety: it will apply all changes or none, and it will lock the row for this listing so that no other process can change it until we finish.
        with transaction.atomic():
            # Re-read the pointer
            self.refresh_from_db(fields=["latest_price_seq"])
            # None -> 1; otherwise the next number.
            seq = (self.latest_price_seq or 0) + 1
            
            new_price = Price(listing=self, seq=seq, value=value)  
            new_price.save()
            
            self.latest_price_seq = seq
            self.save(update_fields=["latest_price_seq", "updated_at"])

    # Record a new promotion for this listing, and update the pointer to the latest promotion.
    def record_promo(self, value, old_value=None, starts_at=None, ends_at=None):
        with transaction.atomic():
            self.refresh_from_db(fields=["latest_promo_seq"])
            seq = (self.latest_promo_seq or 0) + 1

            new_promo = Promo(
                listing=self,
                seq=seq,
                value_uzs=value,
                old_value_uzs=old_value,
                starts_at=starts_at or timezone.now(),
                ends_at=ends_at,
            )
            new_promo.save()
            
            self.latest_promo_seq = seq
            self.save(update_fields=["latest_promo_seq", "updated_at"])


class Price(models.Model):
    # CASCADE is used here because if a listing is deleted, we want to delete all its prices as well.
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="prices")
    seq = models.PositiveIntegerField()
    value_uzs = models.DecimalField("value", max_digits=16, decimal_places=2)
    recorded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        # `-seq` gives us decreasing order, so the latest price will be the first one.
        ordering = ["-seq"]
        constraints = [
            models.UniqueConstraint(
                fields=["listing", "seq"],
                name="unique_price_listing_seq",
            ),
            # We want to ensure that the sequence number is always greater than or equal to 1 (__gte=1), and that the price value is non-negative.
            models.CheckConstraint(condition=models.Q(seq__gte=1), name="price_seq_gte_1"),
            models.CheckConstraint(
                condition=models.Q(value_uzs__gte=0),
                name="price_value_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.value_uzs} (#{self.seq})"


class Promo(models.Model):
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="promos")
    seq = models.PositiveIntegerField()
    value_uzs = models.DecimalField("value", max_digits=16, decimal_places=2)
    old_value_uzs = models.DecimalField(
        "old value", max_digits=16, decimal_places=2, null=True, blank=True
    )
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField(null=True, blank=True)
    recorded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-seq"]
        constraints = [
            models.UniqueConstraint(
                fields=["listing", "seq"],
                name="unique_promo_listing_seq",
            ),
            models.CheckConstraint(condition=models.Q(seq__gte=1), name="promo_seq_gte_1"),
            models.CheckConstraint(
                condition=models.Q(value_uzs__gte=0),
                name="promo_value_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(old_value_uzs__isnull=True) | models.Q(old_value_uzs__gte=0),
                name="promo_old_value_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__isnull=True)
                | models.Q(ends_at__gt=models.F("starts_at")),
                name="promo_ends_after_starts",
            ),
        ]

    def __str__(self):
        return f"{self.value_uzs} (#{self.seq})"
