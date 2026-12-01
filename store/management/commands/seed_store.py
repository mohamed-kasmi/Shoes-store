"""Management command: seed the storefront with demo products and images."""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils.text import slugify
from PIL import Image, ImageDraw, ImageOps

from admin_panel.models import Category, Product, ProductImage

# (name, category, price, colors, sizes, description, gender)
PRODUCTS = [
    ("Aero Runner Pro", "Sneakers", "129.00", "Black,White,Navy", "39,40,41,42,43,44",
     "Lightweight performance sneaker with a breathable knit upper and responsive foam sole.", "men"),
    ("City Canvas Classic", "Sneakers", "69.00", "White,Beige,Black", "38,39,40,41,42,43",
     "Everyday canvas sneaker with a cushioned insole and a clean, minimal silhouette.", "unisex"),
    ("Retro Court 88", "Sneakers", "99.00", "White,Red,Navy", "40,41,42,43,44",
     "A vintage-inspired court shoe with premium leather panels and a gum rubber outsole.", "men"),
    ("Trail Blazer GTX", "Boots", "189.00", "Brown,Black,Olive", "40,41,42,43,44,45",
     "Rugged hiking boot with a waterproof membrane, reinforced toe cap and grippy lug sole.", "men"),
    ("Chelsea Leather Boot", "Boots", "159.00", "Brown,Black", "39,40,41,42,43,44",
     "Timeless Chelsea boot in full-grain leather with elastic side panels and a stacked heel.", "women"),
    ("Urban Hiker Mid", "Boots", "139.00", "Tan,Black", "40,41,42,43,44",
     "A city-ready mid boot with a padded collar and shock-absorbing sole.", "unisex"),
    ("Summer Strap Sandal", "Sandals", "49.00", "Tan,White,Black", "38,39,40,41,42,43",
     "Adjustable leather sandal with a contoured footbed for all-day comfort.", "women"),
    ("Coast Slide", "Sandals", "39.00", "Black,Navy,Beige", "39,40,41,42,43,44",
     "Easy slip-on slide with a soft EVA footbed, perfect for the beach or the city.", "unisex"),
    ("Riviera Fisherman", "Sandals", "79.00", "Brown,Tan", "40,41,42,43,44",
     "Woven leather fisherman sandal with a durable rubber sole and breathable lining.", "women"),
    ("Oxford Heritage", "Formal", "179.00", "Black,Brown", "40,41,42,43,44,45",
     "Classic Goodyear-welted Oxford in polished leather — made for the boardroom.", "men"),
    ("Derby Essential", "Formal", "149.00", "Black,Brown,Navy", "39,40,41,42,43,44",
     "Versatile Derby shoe with a sleek profile and a comfortable cushioned insole.", "men"),
    ("Penny Loafer", "Loafers", "129.00", "Brown,Black,Burgundy", "39,40,41,42,43,44",
     "Hand-stitched penny loafer in soft leather with a flexible leather sole.", "unisex"),
    ("Suede Tassel Loafer", "Loafers", "139.00", "Beige,Navy,Brown", "40,41,42,43,44",
     "Refined suede loafer with tassel detailing and a lightly padded footbed.", "women"),
    ("Cloud Comfort Slip-on", "Loafers", "89.00", "Black,Gray", "38,39,40,41,42,43",
     "Featherlight slip-on with a memory-foam footbed for effortless everyday wear.", "unisex"),
    ("Motion Trainer X", "Sneakers", "119.00", "Black,Blue,White", "40,41,42,43,44,45",
     "Cross-training shoe with a stable heel, flexible forefoot and breathable mesh.", "men"),
    ("Bloom Court Sneaker", "Sneakers", "109.00", "White,Pink,Beige", "36,37,38,39,40,41",
     "Fresh court sneaker with a soft leather upper and cushioned everyday insole.", "women"),
    ("Luna Ankle Boot", "Boots", "149.00", "Black,Brown,Beige", "36,37,38,39,40,41",
     "Sleek ankle boot with a block heel and stretch side panel for easy wear.", "women"),
    ("Soleil Strap Sandal", "Sandals", "59.00", "Tan,White,Pink", "36,37,38,39,40,41",
     "Lightweight summer sandal with adjustable straps and a padded footbed.", "women"),
    ("Elegance Pump", "Formal", "139.00", "Black,Navy,Red", "37,38,39,40,41,42",
     "Classic pointed-toe pump with a comfortable mid heel for work or evenings out.", "women"),
    ("Pearl Slip-on", "Loafers", "95.00", "White,Beige,Navy", "36,37,38,39,40,41",
     "Polished slip-on loafer with a low heel and softly lined footbed.", "women"),
    ("Terra Trail Runner", "Sneakers", "145.00", "Olive,Black,Gray", "40,41,42,43,44,45",
     "All-terrain runner with a rugged outsole and water-resistant upper.", "men"),
    ("Executive Oxford", "Formal", "195.00", "Black,Brown", "41,42,43,44,45,46",
     "Refined Oxford with hand-finished leather and a cushioned leather sole.", "men"),
]

# Background / upper / accent palettes used to draw the demo images.
PALETTES = [
    ("#F3EFE8", "#0B2B26", "#F4A261"),
    ("#EAE7E0", "#6F4E37", "#E6B9A6"),
    ("#F7F5F0", "#1B2A4A", "#E6B9A6"),
]


def _shift(hex_color, amount):
    """Lighten (positive) or darken (negative) a hex color."""
    value = hex_color.lstrip("#")
    r, g, b = (int(value[i:i + 2], 16) for i in (0, 2, 4))
    r = max(0, min(255, r + amount))
    g = max(0, min(255, g + amount))
    b = max(0, min(255, b + amount))
    return f"#{r:02x}{g:02x}{b:02x}"


def draw_shoe(path, background, upper, accent, mirrored=False):
    """Draw a simple, stylized shoe illustration and save it as JPEG."""
    width, height = 900, 700
    image = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(image)

    # Soft background shapes.
    draw.ellipse((-180, -220, 420, 380), fill=_shift(background, 8))
    draw.ellipse((540, 380, 1080, 900), fill=_shift(background, -6))

    # Ground shadow.
    draw.ellipse((150, 505, 780, 595), fill=_shift(background, -18))

    # Sole.
    draw.rounded_rectangle((165, 468, 745, 548), radius=40, fill="#F7F5F0")
    draw.line((195, 505, 715, 505), fill="#D9D4C9", width=4)

    # Upper.
    upper_points = [
        (235, 478), (275, 360), (390, 318), (515, 342),
        (575, 415), (720, 468), (700, 490), (250, 490),
    ]
    draw.polygon(upper_points, fill=upper)

    # Toe cap and heel counter.
    draw.ellipse((575, 390, 745, 500), fill=accent)
    draw.rounded_rectangle((222, 380, 320, 492), radius=26, fill=accent)

    # Laces.
    for index in range(4):
        y = 372 + index * 23
        draw.line((360, y, 505, y + 20), fill="#F7F5F0", width=9)

    # Side stripe.
    draw.line((330, 448, 565, 398), fill=accent, width=14)

    # Eyelets.
    for index in range(4):
        x = 370 + index * 34
        y = 372 + index * 22
        draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill="#1E1E1E")

    if mirrored:
        image = ImageOps.mirror(image)

    image.save(path, "JPEG", quality=90)


class Command(BaseCommand):
    help = "Seed the storefront with demo categories, products and generated images."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing seeded products before recreating them.",
        )

    def handle(self, *args, **options):
        media_root = Path(settings.MEDIA_ROOT)
        main_dir = media_root / "products" / "main"
        gallery_dir = media_root / "products" / "gallery"
        main_dir.mkdir(parents=True, exist_ok=True)
        gallery_dir.mkdir(parents=True, exist_ok=True)

        if options["reset"]:
            Product.objects.filter(name__in=[p[0] for p in PRODUCTS]).delete()

        created_count = 0
        for index, (name, category_name, price, colors, sizes, description, gender) in enumerate(PRODUCTS):
            category, _ = Category.objects.get_or_create(
                name=category_name,
                defaults={
                    "slug": slugify(category_name),
                    "description": f"{category_name} for every occasion.",
                },
            )
            defaults = {
                "category": category,
                "gender": gender,
                "price": price,
                "colors": colors,
                "sizes": sizes,
                "description": description,
                "stock_quantity": 18 + (index * 3) % 30,
                "is_active": True,
            }
            product, created = Product.objects.get_or_create(
                name=name, defaults=defaults
            )
            if created:
                created_count += 1
            else:
                # Refresh descriptive fields but keep the current stock level.
                for field in ("category", "gender", "price", "colors", "sizes", "description", "is_active"):
                    setattr(product, field, defaults[field])
                product.save(update_fields=[
                    "category", "gender", "price", "colors", "sizes", "description", "is_active",
                ])

            slug = slugify(name)
            palette = PALETTES[index % len(PALETTES)]

            # Main image (only generate when missing).
            if not product.main_image:
                filename = f"seed-{slug}.jpg"
                draw_shoe(main_dir / filename, *palette)
                product.main_image.name = f"products/main/{filename}"
                product.save(update_fields=["main_image"])

            # Gallery images.
            if not product.images.exists():
                for number in range(2):
                    gallery_palette = PALETTES[(index + number + 1) % len(PALETTES)]
                    filename = f"seed-{slug}-{number + 1}.jpg"
                    draw_shoe(
                        gallery_dir / filename,
                        *gallery_palette,
                        mirrored=bool(number % 2),
                    )
                    ProductImage.objects.create(
                        product=product,
                        image=f"products/gallery/{filename}",
                        alt_text=f"{name} view {number + 1}",
                    )

        # Make sure products created by other seed commands also get an image,
        # so the storefront never shows empty cards.
        extra_index = len(PRODUCTS)
        for product in Product.objects.filter(is_active=True):
            needs_main = (
                not product.main_image
                or not Path(product.main_image.path).exists()
            )
            if not needs_main and product.images.exists():
                continue

            slug = slugify(product.name) or f"product-{product.pk}"
            palette = PALETTES[extra_index % len(PALETTES)]
            extra_index += 1

            if needs_main:
                filename = f"seed-{product.pk}-{slug}.jpg"
                draw_shoe(main_dir / filename, *palette)
                product.main_image.name = f"products/main/{filename}"
                product.save(update_fields=["main_image"])

            if not product.images.exists():
                for number in range(2):
                    gallery_palette = PALETTES[(extra_index + number) % len(PALETTES)]
                    filename = f"seed-{product.pk}-{slug}-{number + 1}.jpg"
                    draw_shoe(
                        gallery_dir / filename,
                        *gallery_palette,
                        mirrored=bool(number % 2),
                    )
                    ProductImage.objects.create(
                        product=product,
                        image=f"products/gallery/{filename}",
                        alt_text=f"{product.name} view {number + 1}",
                    )

        total = Product.objects.count()
        self.stdout.write(self.style.SUCCESS(
            f"Store seeded: {created_count} new product(s), {total} product(s) total."
        ))
