"""Integration tests for the storefront (browse, cart, checkout and Stripe)."""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from admin_panel.models import Category, Order, OrderItem, Product


class StorefrontTests(TestCase):
    """Exercise the main customer journeys end to end."""

    def setUp(self):
        self.category = Category.objects.create(
            name="Sneakers", description="Everyday sneakers"
        )
        self.product = Product.objects.create(
            name="Test Runner",
            description="A test shoe.",
            category=self.category,
            price=Decimal("100.00"),
            stock_quantity=10,
            colors="Black,White",
            sizes="40,41",
            is_active=True,
        )

    # -- browsing -------------------------------------------------------
    def test_home_page(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Runner")
        self.assertContains(response, "Shop by category")

    def test_product_list_and_search(self):
        response = self.client.get(reverse("store:product_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Runner")

        response = self.client.get(reverse("store:product_list"), {"q": "Runner"})
        self.assertContains(response, "Test Runner")

        response = self.client.get(reverse("store:product_list"), {"q": "Nothing"})
        self.assertContains(response, "No products found")

    def test_category_filter(self):
        response = self.client.get(
            reverse("store:category_detail", args=[self.category.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Runner")

    def test_product_detail(self):
        response = self.client.get(
            reverse("store:product_detail", args=[self.product.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Black")
        self.assertContains(response, "40")
        self.assertContains(response, "Unisex")

    # -- cart -----------------------------------------------------------
    def test_add_to_cart_requires_variant(self):
        url = reverse("store:cart_add", args=[self.product.pk])
        self.client.post(url, {"quantity": 1})
        self.assertEqual(self.client.session.get("store_cart"), {})

    def test_add_update_and_remove_cart_line(self):
        url = reverse("store:cart_add", args=[self.product.pk])
        self.client.post(url, {"quantity": 2, "color": "Black", "size": "40"})

        cart = self.client.session["store_cart"]
        self.assertEqual(len(cart), 1)
        key = next(iter(cart))
        self.assertEqual(cart[key]["quantity"], 2)

        self.client.post(
            reverse("store:cart_update"), {"key": key, "quantity": 3}
        )
        self.assertEqual(self.client.session["store_cart"][key]["quantity"], 3)

        response = self.client.get(reverse("store:cart_detail"))
        self.assertContains(response, "Test Runner")
        self.assertContains(response, "$300.00")

        self.client.post(reverse("store:cart_remove"), {"key": key})
        self.assertEqual(self.client.session["store_cart"], {})

    def test_ajax_add_to_cart(self):
        response = self.client.post(
            reverse("store:cart_add", args=[self.product.pk]),
            {"quantity": 1, "color": "White", "size": "41"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["cart_count"], 1)

    def test_quantity_is_capped_at_stock(self):
        url = reverse("store:cart_add", args=[self.product.pk])
        self.client.post(url, {"quantity": 2, "color": "Black", "size": "40"})
        key = next(iter(self.client.session["store_cart"]))
        self.client.post(
            reverse("store:cart_update"), {"key": key, "quantity": 999}
        )
        self.assertEqual(self.client.session["store_cart"][key]["quantity"], 10)

    # -- checkout -------------------------------------------------------
    def _fill_cart(self, quantity=1):
        self.client.post(
            reverse("store:cart_add", args=[self.product.pk]),
            {"quantity": quantity, "color": "Black", "size": "40"},
        )

    def test_checkout_creates_order_and_decrements_stock(self):
        self._fill_cart()
        response = self.client.post(reverse("store:checkout"), {
            "full_name": "Jane Doe",
            "phone": "+1 555 123 4567",
            "email": "jane@example.com",
            "country": "USA",
            "city": "New York",
            "address": "123 Market Street",
            "postal_code": "10001",
            "notes": "Leave at the door",
            "delivery_method": "express",
            "payment_method": "cod",
        })
        self.assertRedirects(response, reverse("store:order_confirmation"))

        order = Order.objects.get()
        self.assertEqual(order.full_name, "Jane Doe")
        self.assertEqual(order.delivery_method, "express")
        self.assertEqual(order.delivery_fee, Decimal("12.00"))
        self.assertEqual(order.total, Decimal("112.00"))
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.first().color, "Black")
        self.assertEqual(order.items.first().size, "40")

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 9)
        self.assertEqual(self.client.session["store_cart"], {})

        response = self.client.get(reverse("store:order_confirmation"))
        self.assertContains(response, order.order_number)

    def test_free_delivery_over_threshold(self):
        self._fill_cart(quantity=2)
        response = self.client.post(reverse("store:checkout"), {
            "full_name": "Jane Doe",
            "phone": "+1 555 123 4567",
            "email": "jane@example.com",
            "country": "USA",
            "city": "New York",
            "address": "123 Market Street",
            "postal_code": "10001",
            "delivery_method": "express",
            "payment_method": "cod",
        })
        self.assertRedirects(response, reverse("store:order_confirmation"))
        order = Order.objects.get()
        self.assertEqual(order.delivery_fee, Decimal("0.00"))
        self.assertEqual(order.total, Decimal("200.00"))

    def test_checkout_rejects_invalid_phone(self):
        self._fill_cart()
        response = self.client.post(reverse("store:checkout"), {
            "full_name": "Jane Doe",
            "phone": "abc",
            "email": "jane@example.com",
            "country": "USA",
            "city": "New York",
            "address": "123 Market Street",
            "postal_code": "10001",
            "delivery_method": "standard",
            "payment_method": "cod",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enter a valid phone number")
        self.assertEqual(Order.objects.count(), 0)

    def test_empty_cart_redirects_from_checkout(self):
        response = self.client.get(reverse("store:checkout"))
        self.assertRedirects(response, reverse("store:product_list"))

    # -- men / women sections and filters --------------------------------
    def test_men_section_includes_unisex_but_not_women_only(self):
        Product.objects.create(
            name="Women Only Boot", price=Decimal("90.00"), gender="women",
            stock_quantity=5, is_active=True,
        )
        response = self.client.get(reverse("store:men_section"))
        self.assertContains(response, "Test Runner")
        self.assertNotContains(response, "Women Only Boot")

    def test_women_category_slug_section(self):
        Product.objects.create(
            name="Women Court Sneaker", category=self.category,
            price=Decimal("80.00"), gender="women",
            stock_quantity=5, is_active=True,
        )
        response = self.client.get(
            reverse("store:women_category", args=[self.category.slug])
        )
        self.assertContains(response, "Women Court Sneaker")
        # The unisex test product is visible in both sections.
        self.assertContains(response, "Test Runner")

    def test_color_size_price_and_sort_filters(self):
        Product.objects.create(
            name="Red Runner", category=self.category, price=Decimal("200.00"),
            stock_quantity=5, colors="Red", sizes="42", is_active=True,
        )
        url = reverse("store:product_list")

        response = self.client.get(url, {"color": "Red"})
        self.assertContains(response, "Red Runner")
        self.assertNotContains(response, "Test Runner")

        response = self.client.get(url, {"size": "42"})
        self.assertContains(response, "Red Runner")

        response = self.client.get(url, {"min_price": "150"})
        self.assertContains(response, "Red Runner")
        self.assertNotContains(response, "Test Runner")

        response = self.client.get(url, {"sort": "price_desc"})
        self.assertEqual(response.context["products"][0].name, "Red Runner")

    # -- Stripe / Visa payments ------------------------------------------
    def _checkout_data(self, payment_method):
        return {
            "full_name": "Jane Doe",
            "phone": "+1 555 123 4567",
            "email": "jane@example.com",
            "country": "USA",
            "city": "New York",
            "address": "123 Market Street",
            "postal_code": "10001",
            "delivery_method": "standard",
            "payment_method": payment_method,
        }

    @patch("store.views.create_checkout_session")
    def test_visa_checkout_creates_pending_order(self, mock_create):
        mock_create.return_value = SimpleNamespace(
            id="cs_test_123", url="https://checkout.stripe.com/c/pay/cs_test_123"
        )
        self._fill_cart()
        response = self.client.post(
            reverse("store:checkout"), self._checkout_data("visa")
        )
        self.assertRedirects(
            response, "https://checkout.stripe.com/c/pay/cs_test_123",
            fetch_redirect_response=False,
        )
        order = Order.objects.get()
        self.assertEqual(order.status, "pending")
        self.assertEqual(order.payment_status, "unpaid")
        self.assertEqual(order.stripe_session_id, "cs_test_123")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 10)
        self.assertEqual(len(self.client.session["store_cart"]), 1)

    @patch("store.views.create_checkout_session")
    @patch("store.views.retrieve_checkout_session")
    def test_stripe_success_marks_order_paid(self, mock_retrieve, mock_create):
        mock_create.return_value = SimpleNamespace(
            id="cs_test_456", url="https://checkout.stripe.com/c/pay/cs_test_456"
        )
        self._fill_cart()
        self.client.post(reverse("store:checkout"), self._checkout_data("visa"))
        order = Order.objects.get()

        mock_retrieve.return_value = {
            "id": "cs_test_456",
            "payment_status": "paid",
            "client_reference_id": str(order.pk),
        }
        response = self.client.get(
            reverse("store:payment_success"), {"session_id": "cs_test_456"}
        )
        self.assertRedirects(response, reverse("store:order_confirmation"))

        order.refresh_from_db()
        self.assertEqual(order.payment_status, "paid")
        self.assertEqual(order.status, "completed")
        self.assertIsNotNone(order.paid_at)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 9)
        self.assertEqual(self.client.session["store_cart"], {})

        response = self.client.get(reverse("store:order_confirmation"))
        self.assertContains(response, "Visa Card (online)")
        self.assertContains(response, "Paid")

    @patch("store.views.create_checkout_session")
    def test_payment_cancel_keeps_cart_and_marks_failed(self, mock_create):
        mock_create.return_value = SimpleNamespace(
            id="cs_test_789", url="https://checkout.stripe.com/c/pay/cs_test_789"
        )
        self._fill_cart()
        self.client.post(reverse("store:checkout"), self._checkout_data("visa"))
        order = Order.objects.get()

        response = self.client.get(
            reverse("store:payment_cancel"), {"order": order.pk}
        )
        self.assertRedirects(response, reverse("store:checkout"))
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "failed")
        self.assertEqual(len(self.client.session["store_cart"]), 1)

    def test_webhook_rejects_invalid_signature(self):
        response = self.client.post(
            reverse("store:stripe_webhook"), "{}", content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)

    @patch("store.views.stripe.Webhook.construct_event")
    def test_webhook_confirms_payment_once(self, mock_event):
        order = Order.objects.create(
            full_name="Jane Doe", status="pending", payment_method="visa",
            payment_status="unpaid", total=Decimal("100.00"),
        )
        OrderItem.objects.create(
            order=order, product=self.product, quantity=1, price=Decimal("100.00"),
            color="Black", size="40",
        )
        mock_event.return_value = {
            "type": "checkout.session.completed",
            "data": {"object": {
                "id": "cs_test_webhook",
                "payment_status": "paid",
                "client_reference_id": str(order.pk),
            }},
        }
        response = self.client.post(
            reverse("store:stripe_webhook"), "{}",
            content_type="application/json", HTTP_STRIPE_SIGNATURE="test_sig",
        )
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "paid")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 9)

        # Duplicate webhook delivery must not reduce stock twice.
        self.client.post(
            reverse("store:stripe_webhook"), "{}",
            content_type="application/json", HTTP_STRIPE_SIGNATURE="test_sig",
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 9)
