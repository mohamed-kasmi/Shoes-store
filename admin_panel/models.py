"""Models for the admin_panel app (shoe store back-office)."""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class Category(models.Model):
    """Product category (e.g. Sneakers, Boots, Sandals, Formal)."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Categories"

    def save(self, *args, **kwargs):
        # Auto-generate a stable URL slug for categories created in the admin.
        if not self.slug:
            self.slug = slugify(self.name) or f"category-{self.pk or 0}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(models.Model):
    """A shoe product."""

    GENDER_CHOICES = [
        ("men", "Men"),
        ("women", "Women"),
        ("unisex", "Unisex"),
    ]

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="products"
    )
    price = models.DecimalField(max_digits=10, decimal_places=2)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, default="unisex")
    stock_quantity = models.PositiveIntegerField(default=0)
    # Comma-separated lists, e.g. "38,39,40,41" and "Black,White"
    sizes = models.CharField(max_length=200, blank=True, help_text="Comma-separated sizes")
    colors = models.CharField(max_length=200, blank=True, help_text="Comma-separated colors")
    main_image = models.ImageField(upload_to="products/main/", blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    @property
    def in_stock(self):
        return self.stock_quantity > 0

    @property
    def color_list(self):
        """Return the colors as a clean list (from the comma-separated field)."""
        return [c.strip() for c in self.colors.split(",") if c.strip()]

    @property
    def size_list(self):
        """Return the sizes as a clean list (from the comma-separated field)."""
        return [s.strip() for s in self.sizes.split(",") if s.strip()]


class ProductImage(models.Model):
    """Additional images for a product."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/gallery/")
    alt_text = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"Image for {self.product.name}"


class Order(models.Model):
    """A customer order."""

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    DELIVERY_CHOICES = [
        ("standard", "Standard Delivery (3-5 days)"),
        ("express", "Express Delivery (1-2 days)"),
    ]

    PAYMENT_CHOICES = [
        ("visa", "Visa Card (online)"),
        ("cod", "Cash on Delivery"),
    ]

    PAYMENT_STATUS_CHOICES = [
        ("unpaid", "Unpaid"),
        ("paid", "Paid"),
        ("failed", "Failed"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="orders"
    )
    order_number = models.CharField(max_length=20, unique=True, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="completed")

    # Delivery / contact information
    full_name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    country = models.CharField(max_length=100, blank=True)
    city = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    notes = models.TextField(blank=True)
    delivery_method = models.CharField(max_length=20, choices=DELIVERY_CHOICES, default="standard")
    payment_method = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default="cod")
    payment_status = models.CharField(
        max_length=10, choices=PAYMENT_STATUS_CHOICES, default="unpaid"
    )
    stripe_session_id = models.CharField(max_length=255, blank=True, null=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))

    total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order {self.order_number or '#' + str(self.pk)} - {self.status}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Generate a human-friendly order number once the PK is available.
        if not self.order_number:
            self.order_number = f"BAL-{self.pk:06d}"
            super().save(update_fields=["order_number"])

    @property
    def subtotal(self):
        """Sum of line items (without the delivery fee)."""
        return sum((item.subtotal for item in self.items.all()), Decimal("0.00"))

    def recalculate_total(self):
        self.total = self.subtotal + self.delivery_fee
        self.save(update_fields=["total"])


class OrderItem(models.Model):
    """Line item of an order."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, blank=True, related_name="order_items")
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)  # price at time of order
    color = models.CharField(max_length=50, blank=True)
    size = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return f"{self.quantity} x {self.product}"

    @property
    def subtotal(self):
        return self.price * self.quantity