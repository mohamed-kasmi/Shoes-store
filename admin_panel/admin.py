"""Admin registration for admin_panel models."""
from django.contrib import admin

from .models import Category, Order, OrderItem, Product, ProductImage


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "created_at"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "gender", "category", "price", "stock_quantity", "is_active"]
    list_filter = ["gender", "category", "is_active"]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    # Payment status is visible here as well as on the storefront confirmation.
    list_display = [
        "order_number", "full_name", "status", "payment_method",
        "payment_status", "paid_at", "total",
    ]
    list_filter = ["status", "payment_method", "payment_status"]


admin.site.register(ProductImage)
admin.site.register(OrderItem)
