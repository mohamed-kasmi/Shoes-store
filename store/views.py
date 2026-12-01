"""Storefront views: browse, product detail, cart, checkout and payments."""
from decimal import Decimal, InvalidOperation

import stripe
from django.conf import settings
from django.contrib import messages
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Greatest
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import DetailView, ListView, TemplateView

from admin_panel.models import Category, Order, OrderItem, Product

from .cart import Cart
from .forms import CheckoutForm
from .payments import (
    configure_stripe, create_checkout_session, mark_order_paid,
    retrieve_checkout_session,
)

PRODUCTS_PER_PAGE = 12

# Friendly icons used when a category has no image yet.
CATEGORY_ICONS = {
    "sneakers": "bi bi-lightning-charge",
    "boots": "bi bi-shield-shaded",
    "sandals": "bi bi-sun",
    "formal": "bi bi-briefcase",
    "loafers": "bi bi-gem",
    "running": "bi bi-speedometer2",
}


def _token_filter(field, value):
    """Match a value in a comma-separated field without partial matches."""
    return (
        Q(**{f"{field}__iexact": value})
        | Q(**{f"{field}__istartswith": f"{value},"})
        | Q(**{f"{field}__iendswith": f",{value}"})
        | Q(**{f"{field}__icontains": f",{value},"})
    )


def _gender_filter(qs, gender):
    """Unisex products belong to both the Men and Women sections."""
    if gender in ("men", "women"):
        return qs.filter(Q(gender=gender) | Q(gender="unisex"))
    if gender == "unisex":
        return qs.filter(gender="unisex")
    return qs


def _split_choices(rows):
    """Turn comma-separated color/size rows into a sorted unique list."""
    values = set()
    for row in rows:
        values.update(part.strip() for part in (row or "").split(",") if part.strip())
    return sorted(values)


# ---------------------------------------------------------------------------
# Home
# ---------------------------------------------------------------------------
class HomeView(TemplateView):
    """Landing page with Men/Women cards, categories and product sections."""

    template_name = "store/home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        categories = list(
            Category.objects.annotate(product_count=Count("products"))[:8]
        )
        for category in categories:
            category.icon = CATEGORY_ICONS.get(
                category.name.strip().lower(), "bi bi-bag"
            )
            sample = (
                Product.objects.filter(category=category, is_active=True)
                .exclude(main_image="")
                .first()
            )
            category.sample_image = sample.main_image.url if sample else None
        ctx["categories"] = categories

        ctx["new_arrivals"] = (
            Product.objects.filter(is_active=True)
            .select_related("category")
            .order_by("-created_at")[:8]
        )

        # Best sellers: products with the most units sold.
        best_ids = list(
            OrderItem.objects.values("product")
            .annotate(sold=Sum("quantity"))
            .filter(product__isnull=False)
            .order_by("-sold")
            .values_list("product", flat=True)[:8]
        )
        best = list(
            Product.objects.filter(id__in=best_ids, is_active=True)
            .select_related("category")
        )
        order_map = {pid: i for i, pid in enumerate(best_ids)}
        best.sort(key=lambda p: order_map.get(p.id, 999))
        if len(best) < 4:
            extra = Product.objects.filter(is_active=True).exclude(
                id__in=best_ids
            )[: 8 - len(best)]
            best.extend(extra)
        ctx["best_sellers"] = best[:8]

        # Images for the two large gender cards.
        ctx["men_feature"] = (
            Product.objects.filter(
                gender__in=["men", "unisex"], is_active=True
            ).exclude(main_image="").first()
        )
        ctx["women_feature"] = (
            Product.objects.filter(
                gender__in=["women", "unisex"], is_active=True
            ).exclude(main_image="").first()
        )
        return ctx


# ---------------------------------------------------------------------------
# Product listing
# ---------------------------------------------------------------------------
class ProductListView(ListView):
    """List products with gender, category, color, size, price and search."""

    model = Product
    template_name = "store/product_list.html"
    context_object_name = "products"
    paginate_by = PRODUCTS_PER_PAGE

    def get_queryset(self):
        qs = (
            Product.objects.filter(is_active=True)
            .select_related("category")
            .prefetch_related("images")
        )

        gender = self.kwargs.get("section") or self.request.GET.get("gender", "")
        qs = _gender_filter(qs, gender)

        category_slug = self.kwargs.get("slug") or self.request.GET.get("category", "")
        if category_slug:
            if category_slug.isdigit():  # keep old /category/<id>/ links working
                qs = qs.filter(category_id=int(category_slug))
            else:
                qs = qs.filter(category__slug=category_slug)

        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(name__icontains=q)

        color = self.request.GET.get("color", "").strip()
        if color:
            qs = qs.filter(_token_filter("colors", color))

        size = self.request.GET.get("size", "").strip()
        if size:
            qs = qs.filter(_token_filter("sizes", size))

        params = self.request.GET
        for key, lookup in (("min_price", "price__gte"), ("max_price", "price__lte")):
            raw = params.get(key, "").strip()
            if raw:
                try:
                    qs = qs.filter(**{lookup: Decimal(raw)})
                except (InvalidOperation, ValueError):
                    pass

        sort = self.request.GET.get("sort", "newest")
        sort_map = {
            "price_asc": "price",
            "price_desc": "-price",
            "newest": "-created_at",
        }
        return qs.order_by(sort_map.get(sort, "-created_at"))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        get = self.request.GET
        section = self.kwargs.get("section", "")
        slug = self.kwargs.get("slug") or get.get("category", "")

        ctx["categories"] = Category.objects.all()
        if section in ("men", "women"):
            # Only show categories that actually have products in this section.
            ctx["section_categories"] = Category.objects.filter(
                products__gender__in=[section, "unisex"], products__is_active=True
            ).distinct()
        else:
            ctx["section_categories"] = ctx["categories"]
        ctx["current_section"] = section
        ctx["current_gender"] = section or get.get("gender", "")
        ctx["current_category_slug"] = slug
        ctx["current_q"] = get.get("q", "")
        ctx["current_sort"] = get.get("sort", "newest")
        ctx["current_color"] = get.get("color", "")
        ctx["current_size"] = get.get("size", "")
        ctx["min_price"] = get.get("min_price", "")
        ctx["max_price"] = get.get("max_price", "")

        ctx["active_category"] = Category.objects.filter(slug=slug).first()
        if not ctx["active_category"] and slug.isdigit():
            ctx["active_category"] = Category.objects.filter(pk=slug).first()

        product_rows = Product.objects.filter(is_active=True)
        ctx["all_colors"] = _split_choices(product_rows.values_list("colors", flat=True))
        ctx["all_sizes"] = _split_choices(product_rows.values_list("sizes", flat=True))
        return ctx


class ProductDetailView(DetailView):
    """Product detail with gallery, color/size selectors and related items."""

    model = Product
    template_name = "store/product_detail.html"
    context_object_name = "product"

    def get_queryset(self):
        return Product.objects.select_related("category").prefetch_related("images")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        product = self.object
        related = Product.objects.filter(
            category=product.category, is_active=True
        ).exclude(pk=product.pk).select_related("category")

        if product.gender == "unisex":
            ctx["related"] = related[:4]
        else:
            ctx["related"] = related.filter(
                Q(gender=product.gender) | Q(gender="unisex")
            )[:4]
        return ctx


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------
def _is_ajax(request):
    return (
        request.headers.get("x-requested-with") == "XMLHttpRequest"
        or "application/json" in request.headers.get("accept", "")
    )


def cart_add(request, product_id):
    """Add a product variant to the cart. Supports AJAX + normal form posts."""
    product = get_object_or_404(Product, id=product_id, is_active=True)
    if request.method != "POST":
        return redirect("store:product_detail", pk=product.id)

    color = (request.POST.get("color") or "").strip()
    size = (request.POST.get("size") or "").strip()
    try:
        quantity = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1
    quantity = max(1, quantity)

    errors = []
    if product.color_list and not color:
        errors.append("Please select a color.")
    elif product.color_list and color not in product.color_list:
        errors.append("Please choose a valid color.")
    if product.size_list and not size:
        errors.append("Please select a size.")
    elif product.size_list and size not in product.size_list:
        errors.append("Please choose a valid size.")

    cart = Cart(request)
    existing = cart.cart.get(
        cart._make_key(product.id, color, size), {}
    ).get("quantity", 0)
    if existing + quantity > product.stock_quantity:
        errors.append(
            f"Only {product.stock_quantity} item(s) in stock "
            f"({existing} already in your cart)."
        )

    if errors:
        if _is_ajax(request):
            return JsonResponse({"ok": False, "errors": errors}, status=400)
        for error in errors:
            messages.error(request, error)
        return redirect("store:product_detail", pk=product.id)

    cart.add(product=product, quantity=quantity, color=color, size=size)
    count = len(cart)
    message = f"Added '{product.name}' to your cart."

    if _is_ajax(request):
        return JsonResponse({"ok": True, "cart_count": count, "message": message})
    messages.success(request, message)
    return redirect("store:product_detail", pk=product.id)


def cart_detail(request):
    """Show the cart contents and summary."""
    cart = Cart(request)
    method = request.GET.get("delivery", "standard")
    if method not in ("standard", "express"):
        method = "standard"
    return render(request, "store/cart.html", {
        "cart": cart,
        "lines": list(cart),
        "subtotal": cart.get_subtotal(),
        "delivery_fee": cart.get_delivery_fee(method),
        "total": cart.get_total(method),
        "delivery_method": method,
    })


def cart_update(request):
    """Update the quantity of a cart line."""
    if request.method == "POST":
        key = request.POST.get("key")
        try:
            quantity = int(request.POST.get("quantity", 1))
        except (TypeError, ValueError):
            quantity = 1
        cart = Cart(request)
        line = cart.cart.get(key)
        if line:
            product = Product.objects.filter(pk=line["product_id"]).first()
            if product and quantity > product.stock_quantity:
                quantity = product.stock_quantity
                messages.warning(
                    request,
                    f"Only {product.stock_quantity} item(s) of "
                    f"'{product.name}' are available.",
                )
        cart.update(key, quantity)
        if quantity > 0:
            messages.success(request, "Cart updated.")
    return redirect("store:cart_detail")


def cart_remove(request):
    """Remove a single line from the cart."""
    if request.method == "POST":
        Cart(request).remove(request.POST.get("key"))
        messages.success(request, "Item removed from cart.")
    return redirect("store:cart_detail")


def cart_clear(request):
    """Empty the whole cart."""
    if request.method == "POST":
        Cart(request).clear()
        messages.info(request, "Your cart is now empty.")
    return redirect("store:cart_detail")


# ---------------------------------------------------------------------------
# Checkout & orders
# ---------------------------------------------------------------------------
def _create_order_items(order, lines):
    """Snapshot product, price and chosen variant onto the order."""
    for line in lines:
        OrderItem.objects.create(
            order=order,
            product=line["product"],
            quantity=line["quantity"],
            price=line["price"],
            color=line["color"],
            size=line["size"],
        )


def _reduce_stock(lines):
    """Decrease stock for paid/COD orders (never below zero)."""
    for line in lines:
        Product.objects.filter(pk=line["product"].pk).update(
            stock_quantity=Greatest(
                F("stock_quantity") - line["quantity"], 0
            )
        )


def checkout(request):
    """Collect delivery info; create an order and start Visa payment if chosen."""
    cart = Cart(request)
    lines = list(cart)
    if not lines:
        messages.info(request, "Your cart is empty. Add some products first.")
        return redirect("store:product_list")

    if request.method == "POST":
        form = CheckoutForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.user = request.user if request.user.is_authenticated else None
            order.delivery_fee = cart.get_delivery_fee(order.delivery_method)
            order.total = cart.get_subtotal() + order.delivery_fee

            stock_errors = []
            for line in lines:
                if line["quantity"] > line["product"].stock_quantity:
                    stock_errors.append(
                        f"Not enough stock for '{line['product'].name}' "
                        f"(only {line['product'].stock_quantity} left)."
                    )
            if stock_errors:
                for error in stock_errors:
                    messages.error(request, error)
                return _render_checkout(request, cart, form)

            if order.payment_method == "visa":
                # Card orders start unpaid and only reduce stock after Stripe
                # confirms the payment.
                order.status = "pending"
                order.payment_status = "unpaid"
            else:
                order.status = "completed"
                order.payment_status = "unpaid"

            order.save()
            _create_order_items(order, lines)

            if order.payment_method == "visa":
                try:
                    session = create_checkout_session(request, order)
                except (RuntimeError, stripe.error.StripeError) as exc:
                    order.payment_status = "failed"
                    order.save(update_fields=["payment_status"])
                    detail = getattr(exc, "user_message", str(exc))
                    messages.error(
                        request, f"Could not start secure payment: {detail}"
                    )
                    return _render_checkout(request, cart, form)

                order.stripe_session_id = session.id
                order.save(update_fields=["stripe_session_id"])
                # Keep the cart until Stripe confirms the payment.
                request.session["pending_order_id"] = order.id
                return redirect(session.url)

            _reduce_stock(lines)
            cart.clear()
            request.session["last_order_id"] = order.id
            messages.success(
                request, f"Order {order.order_number} placed successfully!"
            )
            return redirect("store:order_confirmation")
    else:
        initial = {}
        if request.user.is_authenticated:
            initial = {
                "full_name": request.user.get_full_name() or request.user.email,
                "email": request.user.email,
            }
        form = CheckoutForm(initial=initial)

    return _render_checkout(request, cart, form)


def _render_checkout(request, cart, form):
    """Render the checkout page with the cart summary."""
    method = request.POST.get("delivery_method") or "standard"
    if method not in ("standard", "express"):
        method = "standard"
    return render(request, "store/checkout.html", {
        "form": form,
        "lines": list(cart),
        "subtotal": cart.get_subtotal(),
        "delivery_fee": cart.get_delivery_fee(method),
        "total": cart.get_total(method),
        "delivery_method": method,
        "stripe_public_key": settings.STRIPE_PUBLIC_KEY,
    })


def payment_success(request):
    """Handle Stripe's return URL: verify payment, then finalize the order."""
    session_id = request.GET.get("session_id", "")
    if not session_id:
        messages.error(request, "No payment session was returned by Stripe.")
        return redirect("store:checkout")

    try:
        session = retrieve_checkout_session(session_id)
    except stripe.error.StripeError as exc:
        detail = getattr(exc, "user_message", str(exc))
        messages.error(request, f"Could not verify payment: {detail}")
        return redirect("store:checkout")

    if session.get("payment_status") != "paid":
        messages.error(request, "Payment was not completed. Please try again.")
        return redirect("store:checkout")

    order_id = session.get("client_reference_id") or (
        session.get("metadata") or {}
    ).get("order_id")
    order = Order.objects.filter(pk=order_id).first()
    pending_id = request.session.get("pending_order_id")
    if not order or (pending_id and order.pk != pending_id):
        messages.error(request, "We could not match that payment to an order.")
        return redirect("store:checkout")

    mark_order_paid(order, session.get("id", ""))
    Cart(request).clear()
    request.session["last_order_id"] = order.id
    request.session.pop("pending_order_id", None)
    messages.success(request, f"Payment received. Order {order.order_number} confirmed!")
    return redirect("store:order_confirmation")


def payment_cancel(request):
    """Handle a cancelled Stripe checkout; keep the cart for a retry."""
    order_id = request.GET.get("order") or request.session.get("pending_order_id")
    order = Order.objects.filter(
        pk=order_id, payment_method="visa", payment_status="unpaid"
    ).first()
    if order:
        order.payment_status = "failed"
        order.save(update_fields=["payment_status"])
    messages.error(
        request,
        "Payment was cancelled. Your cart is still saved, so you can try again.",
    )
    return redirect("store:checkout")


@csrf_exempt
def stripe_webhook(request):
    """Verify Stripe's signature and finalize paid orders reliably."""
    configure_stripe()
    payload = request.body
    signature = request.META.get("HTTP_STRIPE_SIGNATURE", "")

    try:
        event = stripe.Webhook.construct_event(
            payload, signature, settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.error.SignatureVerificationError):
        return JsonResponse({"error": "Invalid Stripe signature"}, status=400)

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        if session.get("payment_status") == "paid":
            order_id = session.get("client_reference_id") or (
                session.get("metadata") or {}
            ).get("order_id")
            order = Order.objects.filter(pk=order_id).first()
            if order:
                mark_order_paid(order, session.get("id", ""))

    return JsonResponse({"status": "ok"})


def order_confirmation(request):
    """Show the confirmation for the most recent order."""
    order_id = request.session.get("last_order_id")
    if not order_id:
        messages.info(request, "No recent order found.")
        return redirect("store:product_list")
    order = get_object_or_404(
        Order.objects.prefetch_related("items__product"), id=order_id
    )
    return render(request, "store/order_confirmation.html", {"order": order})
