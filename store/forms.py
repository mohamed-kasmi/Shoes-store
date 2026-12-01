"""Forms for the storefront checkout."""
import re

from django import forms

from admin_panel.models import Order


class CheckoutForm(forms.ModelForm):
    """Delivery + contact details collected at checkout."""

    REQUIRED_FIELDS = [
        "full_name", "phone", "email", "country",
        "city", "address", "postal_code",
    ]

    class Meta:
        model = Order
        fields = [
            "full_name", "phone", "email",
            "country", "city", "address", "postal_code",
            "notes", "delivery_method", "payment_method",
        ]
        widgets = {
            "full_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Full name"}),
            "phone": forms.TextInput(attrs={"class": "form-control", "placeholder": "+1 555 123 4567"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "placeholder": "you@example.com"}),
            "country": forms.TextInput(attrs={"class": "form-control", "placeholder": "Country"}),
            "city": forms.TextInput(attrs={"class": "form-control", "placeholder": "City / Governorate"}),
            "address": forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "Street, building, apartment..."}),
            "postal_code": forms.TextInput(attrs={"class": "form-control", "placeholder": "Postal code"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 2, "placeholder": "Delivery notes (optional)"}),
            "delivery_method": forms.RadioSelect(attrs={"class": "form-check-input"}),
            "payment_method": forms.RadioSelect(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The model allows blank values (admin-created orders), but the
        # storefront requires the delivery details.
        for name in self.REQUIRED_FIELDS:
            self.fields[name].required = True

    def clean_phone(self):
        phone = (self.cleaned_data.get("phone") or "").strip()
        # Allow digits, spaces, +, -, ( ) and require at least 7 digits.
        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone):
            raise forms.ValidationError("Enter a valid phone number (digits, spaces, +, -, parentheses).")
        if len(re.sub(r"\D", "", phone)) < 7:
            raise forms.ValidationError("Phone number is too short.")
        return phone

    def clean_full_name(self):
        name = (self.cleaned_data.get("full_name") or "").strip()
        if len(name) < 3:
            raise forms.ValidationError("Please enter your full name.")
        return name