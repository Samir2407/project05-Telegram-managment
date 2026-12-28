from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="core/login.html",
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("channel-audience/", views.channel_audience, name="channel_audience"),
    path("lookup/<str:kind>/", views.lookup, name="lookup"),
    path("posts/", views.post_list, name="post_list"),
    path("posts/new/", views.post_create, name="post_create"),
    path("posts/<int:pk>/", views.post_detail, name="post_detail"),
    path("products/", views.product_list, name="product_list"),
    path("products/new/", views.product_create, name="product_create"),
    path("products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("products/<int:product_id>/listings/new/", views.listing_create, name="listing_create"),
    path("listings/<int:pk>/edit/", views.listing_edit, name="listing_edit"),
    path("listings/<int:listing_id>/prices/new/", views.price_create, name="price_create"),
    path("listings/<int:listing_id>/promos/new/", views.promo_create, name="promo_create"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
    path("baskets/", views.basket_list, name="basket_list"),
    path("baskets/new/", views.basket_create, name="basket_create"),
    path("baskets/<int:pk>/", views.basket_detail, name="basket_detail"),
    path("baskets/<int:pk>/edit/", views.basket_edit, name="basket_edit"),
    path("baskets/<int:basket_id>/items/new/", views.basket_item_create, name="basket_item_create"),
    path("basket-items/<int:pk>/edit/", views.basket_item_edit, name="basket_item_edit"),
    path("basket-items/<int:pk>/delete/", views.basket_item_delete, name="basket_item_delete"),
    path("stores/", views.store_list, name="store_list"),
    path("stores/new/", views.store_create, name="store_create"),
    path("stores/<int:pk>/edit/", views.store_edit, name="store_edit"),
    path("settings/", views.settings, name="settings"),
    path("settings/cities/new/", views.city_create, name="city_create"),
    path("settings/cities/<int:pk>/edit/", views.city_edit, name="city_edit"),
    path("settings/categories/new/", views.category_create, name="category_create"),
    path("settings/categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("settings/brands/new/", views.brand_create, name="brand_create"),
    path("settings/brands/<int:pk>/edit/", views.brand_edit, name="brand_edit"),
]
