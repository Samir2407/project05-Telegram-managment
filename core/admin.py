from django.contrib import admin

from .models import (
    Basket,
    BasketItem,
    Brand,
    Category,
    City,
    Listing,
    Post,
    Price,
    Product,
    Promo,
    Store,
    SubscriberCount,
)


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ("name", "hashtag")
    search_fields = ("name", "hashtag")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "name_ru", "category", "brand", "size", "unit")
    list_filter = ("category", "brand", "unit")
    search_fields = ("name", "name_ru", "brand__name", "category__name")


@admin.register(Basket)
class BasketAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(BasketItem)
class BasketItemAdmin(admin.ModelAdmin):
    list_display = ("basket", "product", "quantity")
    list_filter = ("basket",)
    search_fields = ("basket__name", "product__name")


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "address", "is_active", "is_new")
    list_filter = ("city", "is_active", "is_new")
    search_fields = ("name", "address", "city__name")


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = (
        "product",
        "store",
        "is_active",
        "latest_price_seq",
        "latest_promo_seq",
        "updated_at",
    )
    list_filter = ("is_active", "store__city")
    search_fields = ("product__name", "store__name")
    date_hierarchy = "updated_at"


@admin.register(Price)
class PriceAdmin(admin.ModelAdmin):
    list_display = ("listing", "seq", "value_uzs", "starts_at", "recorded_at")
    list_filter = ("listing__store__city",)
    search_fields = ("listing__product__name", "listing__store__name")
    date_hierarchy = "starts_at"


@admin.register(Promo)
class PromoAdmin(admin.ModelAdmin):
    list_display = ("listing", "seq", "value_uzs", "old_value_uzs", "starts_at", "ends_at")
    list_filter = ("listing__store__city",)
    search_fields = ("listing__product__name", "listing__store__name")
    date_hierarchy = "starts_at"


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "rubric", "language", "scheduled_at", "published_at")
    list_filter = ("status", "rubric", "language")
    search_fields = ("text", "extra_hashtags")
    date_hierarchy = "scheduled_at"


@admin.register(SubscriberCount)
class SubscriberCountAdmin(admin.ModelAdmin):
    list_display = ("count", "updated_at")
