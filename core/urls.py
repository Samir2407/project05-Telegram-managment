from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("products/", views.product_list, name="product_list"),
    path("products/new/", views.product_create, name="product_create"),
    path("products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("products/<int:product_id>/listings/new/", views.listing_create, name="listing_create"),
    path("listings/<int:pk>/edit/", views.listing_edit, name="listing_edit"),
    path("listings/<int:listing_id>/prices/new/", views.price_create, name="price_create"),
    path("listings/<int:listing_id>/promos/new/", views.promo_create, name="promo_create"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
    path("stores/", views.store_list, name="store_list"),
    path("stores/new/", views.store_create, name="store_create"),
    path("stores/<int:pk>/edit/", views.store_edit, name="store_edit"),
    path("settings/", views.settings, name="settings"),
    path("settings/cities/new/", views.city_create, name="city_create"),
    path("settings/categories/new/", views.category_create, name="category_create"),
    path("settings/brands/new/", views.brand_create, name="brand_create"),
]
