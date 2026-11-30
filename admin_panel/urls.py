"""URL configuration for the admin_panel app."""
from django.urls import path

from . import views

app_name = "admin_panel"

urlpatterns = [
    # Dashboard
    path("", views.DashboardView.as_view(), name="dashboard"),

    # Products
    path("products/", views.ProductListView.as_view(), name="product_list"),
    path("products/create/", views.ProductCreateView.as_view(), name="product_create"),
    path("products/<int:pk>/", views.ProductDetailView.as_view(), name="product_detail"),
    path("products/<int:pk>/edit/", views.ProductUpdateView.as_view(), name="product_update"),
    path("products/<int:pk>/delete/", views.ProductDeleteView.as_view(), name="product_delete"),

    # Categories
    path("categories/", views.CategoryListView.as_view(), name="category_list"),
    path("categories/create/", views.CategoryCreateView.as_view(), name="category_create"),
    path("categories/<int:pk>/edit/", views.CategoryUpdateView.as_view(), name="category_update"),
    path("categories/<int:pk>/delete/", views.CategoryDeleteView.as_view(), name="category_delete"),

    # Admin Profiles
    path("profiles/", views.AdminProfileListView.as_view(), name="admin_profile_list"),
    path("profiles/create/", views.AdminProfileCreateView.as_view(), name="admin_profile_create"),
    path("profiles/<int:pk>/edit/", views.AdminProfileUpdateView.as_view(), name="admin_profile_update"),
    path("profiles/<int:pk>/delete/", views.AdminProfileDeleteView.as_view(), name="admin_profile_delete"),
    path("profiles/<int:pk>/toggle/", views.AdminProfileToggleActiveView.as_view(), name="admin_profile_toggle"),
]