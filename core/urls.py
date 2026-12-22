from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("products/", views.product_list, name="product_list"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
    path("settings/", views.settings, name="settings"),
    path("settings/cities/new/", views.city_create, name="city_create"),
    path("settings/categories/new/", views.category_create, name="category_create"),
    path("settings/brands/new/", views.brand_create, name="brand_create"),
]
