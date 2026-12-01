"""Stripe Checkout helpers.

Only an order description (names, amounts, quantities) is sent to Stripe.
Raw card numbers, CVC and expiry dates never touch this application —
the customer enters them on Stripe's hosted checkout page.
"""
import stripe
from django.conf import settings
from django.db.models import F
from django.db.models.functions import Greatest
from django.urls import reverse
from django.utils import timezone

from admin_panel.models import Order, Product


def configure_stripe():
    """Set the API key from the environment for every Stripe call."""
    stripe.api_key = settings.STRIPE_SECRET_KEY


def create_checkout_session(request, order):
    """Create a Stripe Checkout session for a pending Visa order."""
    if not settings.STRIPE_SECRET_KEY:
        raise RuntimeError(
            "Stripe is not configured. Set STRIPE_SECRET_KEY in your environment."
        )

    configure_stripe()

    # Send only product names, unit prices and quantities — never card data.
    line_items = []
    for item in order.items.select_related("product"):
        line_items.append({
            "price_data": {
                "currency": "usd",
                "unit_amount": int(item.price * 100),
                "product_data": {"name": item.product.name if item.product else "Product"},
            },
            "quantity": item.quantity,
        })

    success_url = (
        request.build_absolute_uri(reverse("store:payment_success"))
        + "?session_id={CHECKOUT_SESSION_ID}"
    )
    cancel_url = (
        request.build_absolute_uri(reverse("store:payment_cancel"))
        + f"?order={order.pk}"
    )

    return stripe.checkout.Session.create(
        mode="payment",
        payment_method_types=["card"],
        line_items=line_items,
        customer_email=order.email or None,
        client_reference_id=str(order.pk),
        metadata={"order_id": str(order.pk)},
        success_url=success_url,
        cancel_url=cancel_url,
    )


def retrieve_checkout_session(session_id):
    """Fetch a Checkout session from Stripe by its ID."""
    configure_stripe()
    return stripe.checkout.Session.retrieve(session_id)


def mark_order_paid(order, session_id=""):
    """Mark an order paid and reduce stock exactly once.

    Returns True when this call performed the transition, False when the
    order was already paid (webhook + success page may both fire).
    """
    if order.payment_status == "paid":
        return False

    order.payment_status = "paid"
    order.status = "completed"
    order.paid_at = timezone.now()
    if session_id:
        order.stripe_session_id = session_id
    order.save(update_fields=[
        "payment_status", "status", "paid_at", "stripe_session_id",
    ])

    # Reduce stock only when payment is actually confirmed.
    for item in order.items.select_related("product"):
        if item.product:
            Product.objects.filter(pk=item.product.pk).update(
                stock_quantity=Greatest(
                    F("stock_quantity") - item.quantity, 0
                )
            )
    return True
