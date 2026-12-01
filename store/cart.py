"""Session-based shopping cart for the storefront (works for guests and users)."""
from decimal import Decimal

from django.conf import settings

from admin_panel.models import Product

CART_SESSION_KEY = "store_cart"

# Delivery fees per method (kept here so the cart/checkout stay in sync).
DELIVERY_FEES = {
    "standard": Decimal("5.00"),
    "express": Decimal("12.00"),
}

# Orders at or above this amount ship for free (matches the navbar banner).
FREE_DELIVERY_THRESHOLD = Decimal("150.00")


def get_delivery_fee(method):
    """Return the delivery fee for a given method, defaulting to standard."""
    return DELIVERY_FEES.get(method, DELIVERY_FEES["standard"])


class Cart:
    """A cart stored in the user's session.

    Each line is keyed by "product_id|color|size" so the same product can be
    added in different variants.
    """

    def __init__(self, request):
        self.session = request.session
        cart = self.session.get(CART_SESSION_KEY)
        if cart is None:
            cart = self.session[CART_SESSION_KEY] = {}
        self.cart = cart

    # -- helpers ---------------------------------------------------------
    @staticmethod
    def _make_key(product_id, color, size):
        return f"{product_id}|{color}|{size}"

    def save(self):
        self.session[CART_SESSION_KEY] = self.cart
        self.session.modified = True

    # -- mutations -------------------------------------------------------
    def add(self, product, quantity=1, color="", size="", override_quantity=False):
        """Add a product variant to the cart (or increase its quantity)."""
        quantity = max(1, int(quantity))
        key = self._make_key(product.id, color, size)
        if key not in self.cart:
            self.cart[key] = {
                "product_id": product.id,
                "quantity": 0,
                "color": color,
                "size": size,
                "price": str(product.price),
            }
        if override_quantity:
            self.cart[key]["quantity"] = quantity
        else:
            self.cart[key]["quantity"] += quantity
        self.save()

    def update(self, key, quantity):
        """Set the quantity for a line (removes it when quantity <= 0)."""
        if key in self.cart:
            quantity = int(quantity)
            if quantity > 0:
                self.cart[key]["quantity"] = quantity
                self.save()
            else:
                self.remove(key)

    def remove(self, key):
        if key in self.cart:
            del self.cart[key]
            self.save()

    def clear(self):
        self.session[CART_SESSION_KEY] = {}
        self.session.modified = True
        self.cart = {}

    # -- read ------------------------------------------------------------
    def __len__(self):
        """Total number of items (sum of quantities)."""
        return sum(item["quantity"] for item in self.cart.values())

    def __iter__(self):
        """Yield enriched line dicts with product + subtotal."""
        product_ids = {item["product_id"] for item in self.cart.values()}
        products = (
            Product.objects.filter(id__in=product_ids)
            .select_related("category")
            .prefetch_related("images")
        )
        products_map = {p.id: p for p in products}

        for key, item in list(self.cart.items()):
            product = products_map.get(item["product_id"])
            if not product:
                # Product was deleted -> drop the stale line.
                self.remove(key)
                continue
            price = Decimal(item["price"])
            yield {
                "key": key,
                "product": product,
                "quantity": item["quantity"],
                "color": item["color"],
                "size": item["size"],
                "price": price,
                "subtotal": price * item["quantity"],
            }

    def get_subtotal(self):
        return sum((line["subtotal"] for line in self), Decimal("0.00"))

    def get_delivery_fee(self, method="standard"):
        """Delivery is free once the subtotal reaches the threshold."""
        if self.get_subtotal() >= FREE_DELIVERY_THRESHOLD:
            return Decimal("0.00")
        return get_delivery_fee(method)

    def get_total(self, method="standard"):
        return self.get_subtotal() + self.get_delivery_fee(method)