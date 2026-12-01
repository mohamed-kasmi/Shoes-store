"""Forms for the admin panel."""
from django import forms
from django.forms import inlineformset_factory

from .models import Category, Product, ProductImage


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "slug", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Category name"}),
            "slug": forms.TextInput(attrs={"class": "form-control", "placeholder": "sneakers"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Description (optional)"}),
        }


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "description", "category", "gender", "price", "stock_quantity", "sizes", "colors", "main_image", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Product name"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "Description"}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "gender": forms.Select(attrs={"class": "form-select"}),
            "price": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "min": "0.01"}),
            "stock_quantity": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "sizes": forms.TextInput(attrs={"class": "form-control", "placeholder": "38,39,40,41"}),
            "colors": forms.TextInput(attrs={"class": "form-control", "placeholder": "Black,White,Brown"}),
            "main_image": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_price(self):
        price = self.cleaned_data.get("price")
        if price is None or price <= 0:
            raise forms.ValidationError("Price must be greater than zero.")
        return price

    def clean_main_image(self):
        image = self.cleaned_data.get("main_image")
        if image:
            # Validate file type
            valid_types = ["image/jpeg", "image/png", "image/gif", "image/webp"]
            if hasattr(image, "content_type") and image.content_type not in valid_types:
                raise forms.ValidationError("Unsupported image type. Use JPEG, PNG, GIF, or WEBP.")
            # Validate file size (max 5 MB)
            if image.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Image file size must not exceed 5 MB.")
        return image


class ProductImageForm(forms.ModelForm):
    class Meta:
        model = ProductImage
        fields = ["image", "alt_text"]
        widgets = {
            "image": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "alt_text": forms.TextInput(attrs={"class": "form-control", "placeholder": "Alt text (optional)"}),
        }

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image:
            valid_types = ["image/jpeg", "image/png", "image/gif", "image/webp"]
            if hasattr(image, "content_type") and image.content_type not in valid_types:
                raise forms.ValidationError("Unsupported image type. Use JPEG, PNG, GIF, or WEBP.")
            if image.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Image file size must not exceed 5 MB.")
        return image


# Inline formset for managing multiple ProductImages on the Product form
ProductImageFormSet = inlineformset_factory(
    Product,
    ProductImage,
    form=ProductImageForm,
    extra=2,
    can_delete=True,
    fields=["image", "alt_text"],
)