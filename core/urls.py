from django.contrib.auth import views as auth_views
from django.urls import path

from .forms import LoginForm
from .views import api, baskets, dashboard, listings, posts, products, stores
from .views import settings as settings_views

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
    path("", dashboard.dashboard, name="dashboard"),
    path("channel-audience/", api.channel_audience, name="channel_audience"),
    path("lookup/<str:kind>/", api.lookup, name="lookup"),
    path("posts/", posts.post_list, name="post_list"),
    path("posts/new/", posts.post_create, name="post_create"),
    path("posts/generate/", posts.post_generate, name="post_generate"),
    path("posts/<int:pk>/", posts.post_detail, name="post_detail"),
    path("products/", products.product_list, name="product_list"),
    path("products/new/", products.product_create, name="product_create"),
    path("products/<int:pk>/edit/", products.product_edit, name="product_edit"),
    path("products/<int:product_id>/listings/new/", listings.listing_create, name="listing_create"),
    path("listings/<int:pk>/edit/", listings.listing_edit, name="listing_edit"),
    path("listings/<int:listing_id>/prices/new/", listings.price_create, name="price_create"),
    path("listings/<int:listing_id>/promos/new/", listings.promo_create, name="promo_create"),
    path("products/<int:pk>/", products.product_detail, name="product_detail"),
    path("baskets/", baskets.basket_list, name="basket_list"),
    path("baskets/new/", baskets.basket_create, name="basket_create"),
    path("baskets/<int:pk>/", baskets.basket_detail, name="basket_detail"),
    path("baskets/<int:pk>/edit/", baskets.basket_edit, name="basket_edit"),
    path(
        "baskets/<int:basket_id>/items/new/",
        baskets.basket_item_create,
        name="basket_item_create",
    ),
    path("basket-items/<int:pk>/edit/", baskets.basket_item_edit, name="basket_item_edit"),
    path("basket-items/<int:pk>/delete/", baskets.basket_item_delete, name="basket_item_delete"),
    path("stores/", stores.store_list, name="store_list"),
    path("stores/new/", stores.store_create, name="store_create"),
    path("stores/<int:pk>/edit/", stores.store_edit, name="store_edit"),
    path("settings/", settings_views.settings, name="settings"),
    path("settings/cities/new/", settings_views.city_create, name="city_create"),
    path("settings/cities/<int:pk>/edit/", settings_views.city_edit, name="city_edit"),
    path("settings/categories/new/", settings_views.category_create, name="category_create"),
    path("settings/categories/<int:pk>/edit/", settings_views.category_edit, name="category_edit"),
    path("settings/brands/new/", settings_views.brand_create, name="brand_create"),
    path("settings/brands/<int:pk>/edit/", settings_views.brand_edit, name="brand_edit"),
]
