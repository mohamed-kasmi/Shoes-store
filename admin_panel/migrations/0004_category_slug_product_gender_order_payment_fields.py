# Generated manually for the Men/Women + Stripe payment upgrade.

from django.db import migrations, models
from django.utils.text import slugify


def populate_category_slugs(apps, schema_editor):
    """Give every existing category a URL-friendly slug."""
    Category = apps.get_model("admin_panel", "Category")
    for category in Category.objects.all():
        category.slug = slugify(category.name) or f"category-{category.pk}"
        category.save(update_fields=["slug"])


class Migration(migrations.Migration):

    dependencies = [
        ("admin_panel", "0003_backfill_order_numbers"),
    ]

    operations = [
        migrations.AddField(
            model_name="category",
            name="slug",
            field=models.SlugField(blank=True, max_length=120, null=True),
        ),
        migrations.RunPython(populate_category_slugs, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="category",
            name="slug",
            field=models.SlugField(blank=True, max_length=120, unique=True),
        ),
        migrations.AddField(
            model_name="product",
            name="gender",
            field=models.CharField(
                choices=[("men", "Men"), ("women", "Women"), ("unisex", "Unisex")],
                default="unisex",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="payment_status",
            field=models.CharField(
                choices=[("unpaid", "Unpaid"), ("paid", "Paid"), ("failed", "Failed")],
                default="unpaid",
                max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="stripe_session_id",
            field=models.CharField(blank=True, max_length=255, null=True),
        ),
        migrations.AddField(
            model_name="order",
            name="paid_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name="order",
            name="payment_method",
            field=models.CharField(
                choices=[("visa", "Visa Card (online)"), ("cod", "Cash on Delivery")],
                default="cod",
                max_length=20,
            ),
        ),
    ]
