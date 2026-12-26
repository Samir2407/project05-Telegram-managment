from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone


class City(models.Model):
    name = models.CharField("name", max_length=128, unique=True)
    hashtag = models.CharField("hashtag", max_length=64, unique=True)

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
                condition=Q(brand__isnull=False),
                name="uniq_product_name_branded",
            ),
            # in case of unbranded products, we use a different constraint:
            models.UniqueConstraint(
                fields=["name", "unit", "size"],
                condition=Q(brand__isnull=True),
                name="uniq_product_name_unbranded",
            ),
        ]

    def __str__(self):
        return self.name


class Basket(models.Model):
    name = models.CharField("name", max_length=200)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class BasketItem(models.Model):
    basket = models.ForeignKey(Basket, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="basket_items")
    quantity = models.PositiveSmallIntegerField("quantity", default=1)

    class Meta:
        ordering = ["product__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["basket", "product"],
                name="unique_basket_product",
            ),
            models.CheckConstraint(
                condition=Q(quantity__gte=1),
                name="basket_item_quantity_gte_1",
            ),
        ]

    def __str__(self):
        return f"{self.quantity} × {self.product.name}"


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
    def record_price(self, value, starts_at=None):
        # We use a transaction.atomic() to ensure safety: it will apply all changes or none
        with transaction.atomic():
            # Re-read the pointer
            self.refresh_from_db(fields=["latest_price_seq"])
            # None -> 1; otherwise the next number.
            seq = (self.latest_price_seq or 0) + 1

            new_price = Price(
                listing=self,
                seq=seq,
                value_uzs=value,
                starts_at=starts_at or timezone.localdate(),
            )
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
    starts_at = models.DateField("starts at", default=timezone.localdate, db_index=True)
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        # `-seq` gives us decreasing order, so the latest price will be the first one.
        ordering = ["-seq"]
        constraints = [
            models.UniqueConstraint(
                fields=["listing", "seq"],
                name="unique_price_listing_seq",
            ),
            # We want to ensure that the sequence number is always greater than or equal to 1 (__gte=1), and that the price value is non-negative.
            models.CheckConstraint(condition=Q(seq__gte=1), name="price_seq_gte_1"),
            models.CheckConstraint(
                condition=Q(value_uzs__gte=0),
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
            models.CheckConstraint(condition=Q(seq__gte=1), name="promo_seq_gte_1"),
            models.CheckConstraint(
                condition=Q(value_uzs__gte=0),
                name="promo_value_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(old_value_uzs__isnull=True) | Q(old_value_uzs__gte=0),
                name="promo_old_value_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(ends_at__isnull=True) | Q(ends_at__gt=F("starts_at")),
                name="promo_ends_after_starts",
            ),
        ]

    def __str__(self):
        return f"{self.value_uzs} (#{self.seq})"


class Rubric(models.TextChoices):
    # the value of a rubric is also its hashtag
    PROMO = "chegirma", "Promotions"
    PRICE = "narxlar", "Prices"
    COMPARE = "arzon_savat", "Price comparison"
    REVIEW = "obzor", "Product review"
    TIP = "maslahat", "Life hacks"
    NEWS = "yangilik", "News"


class Language(models.TextChoices):
    UZ = "uz", "Uzbek"
    RU = "ru", "Russian"
    EN = "en", "English"


class Post(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SCHEDULED = "scheduled", "Scheduled"
        PUBLISHING = "publishing", "Publishing"
        PUBLISHED = "published", "Published"
        FAILED = "failed", "Failed"

    # drafts may be incomplete, so rubric and text can be empty until scheduling
    rubric = models.CharField("rubric", max_length=32, choices=Rubric.choices, blank=True)
    language = models.CharField(
        "language", max_length=8, choices=Language.choices, default=Language.UZ
    )
    text = models.TextField("text", blank=True)
    photo = models.ImageField(upload_to="posts/", blank=True)
    cities = models.ManyToManyField(City, blank=True, related_name="posts")
    # optional links, filled by the post generators
    stores = models.ManyToManyField(Store, blank=True, related_name="posts")
    products = models.ManyToManyField(Product, blank=True, related_name="posts")
    extra_hashtags = models.CharField("extra hashtags", max_length=255, blank=True)
    scheduled_at = models.DateTimeField("scheduled at", null=True, blank=True)
    # set by the bot, only after the post is actually published
    published_at = models.DateTimeField("published at", null=True, blank=True, editable=False)
    comments_enabled = models.BooleanField("comments enabled", default=True)

    # filled by the bot, not by the operator
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    telegram_message_id = models.BigIntegerField(null=True, blank=True, editable=False)
    # copy of the post in the discussion group, needed to remove comments
    discussion_message_id = models.BigIntegerField(null=True, blank=True, editable=False)
    error = models.TextField(blank=True, editable=False)

    class Meta:
        ordering = ["-scheduled_at", "-pk"]

    def __str__(self):
        return f"#{self.pk} {self.get_rubric_display()}"


class SubscriberCount(models.Model):
    """The last known number of channel subscribers."""

    count = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name="subscriber_count_single_row"),
        ]

    def __str__(self):
        return str(self.count)
