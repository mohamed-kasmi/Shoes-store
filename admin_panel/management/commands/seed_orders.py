"""Management command: seed sample orders for dashboard testing."""
import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from admin_panel.models import Category, Order, OrderItem, Product


SAMPLE_NAMES = [
    "Air Runner", "City Sneaker", "Trail Blazer", "Classic Loafer",
    "Urban Boot", "Summer Sandal", "Formal Oxford", "Sport Trainer",
    "Canvas Slip-on", "Leather Chelsea", "Hiking Boot", "Retro Sneaker",
]


class Command(BaseCommand):
    help = "Seed sample products, categories and orders for testing the dashboard."

    def add_arguments(self, parser):
        parser.add_argument("--products", type=int, default=12, help="Number of products to create")
        parser.add_argument("--orders", type=int, default=40, help="Number of orders to create")
        parser.add_argument("--days", type=int, default=30, help="Spread orders over the last N days")

    def handle(self, *args, **options):
        num_products = options["products"]
        num_orders = options["orders"]
        days = options["days"]

        # Categories
        cat_names = ["Sneakers", "Boots", "Sandals", "Formal"]
        categories = []
        for name in cat_names:
            cat, _ = Category.objects.get_or_create(name=name, defaults={"description": f"{name} category"})
            categories.append(cat)

        # Products
        products = list(Product.objects.all())
        if len(products) < num_products:
            for i in range(num_products - len(products)):
                name = random.choice(SAMPLE_NAMES) + f" #{i + 1}"
                cat = random.choice(categories)
                price = Decimal(str(round(random.uniform(40, 250), 2)))
                stock = random.randint(5, 50)
                p = Product.objects.create(
                    name=name,
                    description=f"Comfortable {cat.name.lower()} shoe.",
                    category=cat,
                    price=price,
                    stock_quantity=stock,
                    sizes="38,39,40,41,42",
                    colors=random.choice(["Black,White", "Brown,Beige", "Black,Red", "Navy,Gray"]),
                    is_active=True,
                )
                products.append(p)

        if not products:
            self.stdout.write(self.style.ERROR("No products available."))
            return

        # Orders
        user = User.objects.filter(is_superuser=True).first() or User.objects.first()
        now = timezone.now()
        created_orders = 0
        for _ in range(num_orders):
            days_ago = random.randint(0, days)
            order_date = now - timedelta(days=days_ago, hours=random.randint(0, 23), minutes=random.randint(0, 59))
            order = Order.objects.create(user=user, status="completed", created_at=order_date)
            # Add 1-4 items
            for _ in range(random.randint(1, 4)):
                product = random.choice(products)
                qty = random.randint(1, 3)
                OrderItem.objects.create(order=order, product=product, quantity=qty, price=product.price)
            order.recalculate_total()
            created_orders += 1

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(categories)} categories, {len(products)} products, {created_orders} orders."
        ))