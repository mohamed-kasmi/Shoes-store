"""URL configuration for the storefront."""
from django.urls import path

from . import views

app_name = "store"

urlpatterns = [
    # Browse
    path("", views.HomeView.as_view(), name="home"),
    path("products/", views.ProductListView.as_view(), name="product_list"),
    path("category/<int:pk>/", views.ProductListView.as_view(), name="category_detail"),
    path(
        "men/", views.ProductListView.as_view(),
        {"section": "men"}, name="men_section",
    ),
    path(
        "women/", views.ProductListView.as_view(),
        {"section": "women"}, name="women_section",
    ),
    path(
        "men/<slug:slug>/", views.ProductListView.as_view(),
        {"section": "men"}, name="men_category",
    ),
    path(
        "women/<slug:slug>/", views.ProductListView.as_view(),
        {"section": "women"}, name="women_category",
    ),
    path("product/<int:pk>/", views.ProductDetailView.as_view(), name="product_detail"),

    # Cart
    path("cart/", views.cart_detail, name="cart_detail"),
    path("cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("cart/update/", views.cart_update, name="cart_update"),
    path("cart/remove/", views.cart_remove, name="cart_remove"),
    path("cart/clear/", views.cart_clear, name="cart_clear"),

    # Checkout
    path("checkout/", views.checkout, name="checkout"),
    path("order/confirmation/", views.order_confirmation, name="order_confirmation"),

    # Stripe payments
    path("payments/success/", views.payment_success, name="payment_success"),
    path("payments/cancel/", views.payment_cancel, name="payment_cancel"),
    path("payments/webhook/", views.stripe_webhook, name="stripe_webhook"),
]
