"""Context processors for the storefront."""
from admin_panel.models import Category

from .cart import Cart


def store_context(request):
    """Expose the live cart count and gender-aware navbar categories."""
    return {
        "cart_item_count": len(Cart(request)),
        "nav_categories": Category.objects.all()[:8],
        "men_categories": Category.objects.filter(
            products__gender__in=["men", "unisex"], products__is_active=True
        ).distinct()[:8],
        "women_categories": Category.objects.filter(
            products__gender__in=["women", "unisex"], products__is_active=True
        ).distinct()[:8],
    }
