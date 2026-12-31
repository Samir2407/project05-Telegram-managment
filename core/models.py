from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _


class City(models.Model):
    name = models.CharField(_("name"), max_length=128, unique=True)
    hashtag = models.CharField(_("hashtag"), max_length=64, unique=True)

    class Meta:
        verbose_name_plural = "cities"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=Q(hashtag__startswith="#"),
                name="city_hashtag_starts_with_hash",
            ),
        ]

    def __str__(self):
        return self.name


class Unit(models.TextChoices):
    KG = "kg", _("kg")
    L = "l", _("l")
    PCS = "pcs", _("pcs")


class Category(models.Model):
    name = models.CharField(_("name"), max_length=128, unique=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Brand(models.Model):
    name = models.CharField(_("name"), max_length=128, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField(_("name"), max_length=200)
    name_ru = models.CharField(_("name in Russian"), max_length=200, blank=True)
    size = models.DecimalField(_("size"), max_digits=16, decimal_places=3)
    unit = models.CharField(_("unit"), max_length=8, choices=Unit.choices)
    category = models.ForeignKey(
        Category,
        verbose_name=_("category"),
        on_delete=models.PROTECT,
        related_name="products",
    )
    brand = models.ForeignKey(
        Brand,
        verbose_name=_("brand"),
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="products",
    )
    description = models.TextField(_("description"), blank=True)
    photo = models.ImageField(_("photo"), upload_to="products/", blank=True)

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
    name = models.CharField(_("name"), max_length=200)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class BasketItem(models.Model):
    basket = models.ForeignKey(
        Basket, verbose_name=_("basket"), on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        Product, verbose_name=_("product"), on_delete=models.PROTECT, related_name="basket_items"
    )
    quantity = models.PositiveSmallIntegerField(_("quantity"), default=1)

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
    name = models.CharField(_("name"), max_length=128)
    city = models.ForeignKey(
        City, verbose_name=_("city"), on_delete=models.PROTECT, related_name="stores"
    )
    address = models.CharField(_("address"), max_length=512, blank=True)
    map_url = models.URLField(_("map url"), max_length=512, blank=True)
    opening_date = models.DateField(_("opening date"), null=True, blank=True)
    is_active = models.BooleanField(_("is active"), default=True)
    is_new = models.BooleanField(_("is new"), default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Listing(models.Model):
    product = models.ForeignKey(
        Product, verbose_name=_("product"), on_delete=models.PROTECT, related_name="listings"
    )
    store = models.ForeignKey(
        Store, verbose_name=_("store"), on_delete=models.PROTECT, related_name="listings"
    )

    # pointers (integers) to the latest price and promo rows
    # editable=False means they won't show up in the admin form
    latest_price_seq = models.PositiveIntegerField(null=True, blank=True, editable=False)
    latest_promo_seq = models.PositiveIntegerField(null=True, blank=True, editable=False)

    is_active = models.BooleanField(_("is active"), default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product", "store"],
                name="unique_listing_product_store",
            ),
        ]

    def __str__(self):
        return gettext("%(product)s from %(store)s") % {
            "product": self.product.name,
            "store": self.store.name,
        }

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
    listing = models.ForeignKey(
        Listing, verbose_name=_("listing"), on_delete=models.CASCADE, related_name="prices"
    )
    seq = models.PositiveIntegerField(_("seq"))
    value_uzs = models.DecimalField(_("value"), max_digits=16, decimal_places=2)
    starts_at = models.DateField(_("starts at"), default=timezone.localdate, db_index=True)
    recorded_at = models.DateTimeField(_("recorded at"), default=timezone.now, db_index=True)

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
    listing = models.ForeignKey(
        Listing, verbose_name=_("listing"), on_delete=models.CASCADE, related_name="promos"
    )
    seq = models.PositiveIntegerField(_("seq"))
    value_uzs = models.DecimalField(_("value"), max_digits=16, decimal_places=2)
    old_value_uzs = models.DecimalField(
        _("old value"), max_digits=16, decimal_places=2, null=True, blank=True
    )
    starts_at = models.DateTimeField(_("starts at"), default=timezone.now)
    ends_at = models.DateTimeField(_("ends at"), null=True, blank=True)
    recorded_at = models.DateTimeField(_("recorded at"), default=timezone.now)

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
    PROMO = "chegirma", _("Promotions")
    PRICE = "narxlar", _("Prices")
    COMPARE = "arzon_savat", _("Price comparison")
    REVIEW = "obzor", _("Product review")
    TIP = "maslahat", _("Life hacks")
    NEWS = "yangilik", _("News")

    @property
    def color_token(self):
        """The palette token that identifies this rubric in charts and buttons."""
        return {
            self.PROMO: "--color-rubric-yellow",
            self.PRICE: "--color-rubric-blue",
            self.COMPARE: "--color-rubric-green",
            self.REVIEW: "--color-rubric-orange",
            self.TIP: "--color-rubric-violet",
            self.NEWS: "--color-rubric-pink",
        }[self]


class Language(models.TextChoices):
    UZ = "uz", _("Uzbek")
    RU = "ru", _("Russian")
    EN = "en", _("English")


class Post(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        SCHEDULED = "scheduled", _("Scheduled")
        PUBLISHING = "publishing", _("Publishing")
        PUBLISHED = "published", _("Published")
        FAILED = "failed", _("Failed")

    # drafts may be incomplete, so rubric and text can be empty until scheduling
    rubric = models.CharField(_("rubric"), max_length=32, choices=Rubric.choices, blank=True)
    language = models.CharField(
        _("language"), max_length=8, choices=Language.choices, default=Language.UZ
    )
    text = models.TextField(_("text"), blank=True)
    photo = models.ImageField(_("photo"), upload_to="posts/", blank=True)
    cities = models.ManyToManyField(
        City, verbose_name=_("cities"), blank=True, related_name="posts"
    )
    # optional links, filled by the post generators
    stores = models.ManyToManyField(
        Store, verbose_name=_("stores"), blank=True, related_name="posts"
    )
    products = models.ManyToManyField(
        Product, verbose_name=_("products"), blank=True, related_name="posts"
    )
    extra_hashtags = models.CharField(_("extra hashtags"), max_length=255, blank=True)
    scheduled_at = models.DateTimeField(_("scheduled at"), null=True, blank=True)
    # set by the bot, only after the post is actually published
    published_at = models.DateTimeField(
        _("published at"), null=True, blank=True, editable=False
    )
    comments_enabled = models.BooleanField(_("comments enabled"), default=True)

    # filled by the bot, not by the operator
    status = models.CharField(
        _("status"), max_length=16, choices=Status.choices, default=Status.DRAFT
    )
    telegram_message_id = models.BigIntegerField(
        _("telegram message id"), null=True, blank=True, editable=False
    )
    # copy of the post in the discussion group, needed to remove comments
    discussion_message_id = models.BigIntegerField(
        _("discussion message id"), null=True, blank=True, editable=False
    )
    error = models.TextField(_("error"), blank=True, editable=False)

    class Meta:
        ordering = ["-scheduled_at", "-pk"]

    def __str__(self):
        return f"#{self.pk} {self.get_rubric_display()}"


class SubscriberCount(models.Model):
    """The last known number of channel subscribers."""

    count = models.PositiveIntegerField(_("count"), default=0)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name="subscriber_count_single_row"),
        ]

    def __str__(self):
        return str(self.count)
