"""Views for the admin panel (HR back-office)."""
import json
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.db.models import Count, Sum, F, Q
from django.db.models.functions import TruncDay, TruncWeek, TruncMonth, TruncYear
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import (
    CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView, View,
)

from .forms import CategoryForm, ProductForm, ProductImageFormSet
from .mixins import HRRequiredMixin
from .models import Category, Order, OrderItem, Product, ProductImage


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class DashboardView(HRRequiredMixin, TemplateView):
    """Sales statistics dashboard with period filtering (day/week/month/year)."""

    template_name = "admin_panel/dashboard.html"

    PERIOD_MAP = {
        "day": ("day", TruncDay),
        "week": ("week", TruncWeek),
        "month": ("month", TruncMonth),
        "year": ("year", TruncYear),
    }

    def get_period(self):
        period = self.request.GET.get("period", "day").lower()
        if period not in self.PERIOD_MAP:
            period = "day"
        return period

    def get_date_range(self, period):
        """Return (start, end) datetimes for the selected period."""
        now = timezone.now()
        if period == "day":
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(days=1)
        elif period == "week":
            start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(weeks=1)
        elif period == "month":
            start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            # next month
            if now.month == 12:
                end = start.replace(year=now.year + 1, month=1)
            else:
                end = start.replace(month=now.month + 1)
        elif period == "year":
            start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
            end = start.replace(year=now.year + 1)
        else:
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end = start + timedelta(days=1)
        return start, end

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        period = self.get_period()
        start, end = self.get_date_range(period)

        # Base queryset of completed orders in range
        orders_qs = Order.objects.filter(
            status="completed", created_at__gte=start, created_at__lt=end
        )

        # Total revenue
        revenue_agg = orders_qs.aggregate(total=Sum("total"))
        total_revenue = revenue_agg["total"] or Decimal("0.00")

        # Number of orders
        num_orders = orders_qs.count()

        # Number of items sold
        items_qs = OrderItem.objects.filter(order__in=orders_qs)
        num_items = items_qs.aggregate(total=Sum("quantity"))["total"] or 0

        # Best-selling products (top 5)
        best_selling = (
            items_qs.values("product__name", "product__id")
            .annotate(qty_sold=Sum("quantity"), revenue=Sum(F("quantity") * F("price")))
            .order_by("-qty_sold")[:5]
        )

        # Sales by category
        sales_by_category = (
            items_qs.values("product__category__name")
            .annotate(qty_sold=Sum("quantity"), revenue=Sum(F("quantity") * F("price")))
            .order_by("-revenue")
        )

        # Sales over time chart data
        trunc_func = self.PERIOD_MAP[period][1]
        chart_qs = (
            orders_qs.annotate(period=trunc_func("created_at"))
            .values("period")
            .annotate(revenue=Sum("total"), orders=Count("id"))
            .order_by("period")
        )
        chart_labels = [str(row["period"]) for row in chart_qs]
        chart_revenue = [float(row["revenue"] or 0) for row in chart_qs]
        chart_orders = [row["orders"] for row in chart_qs]

        ctx.update({
            "period": period,
            "start": start,
            "end": end,
            "total_revenue": total_revenue,
            "num_orders": num_orders,
            "num_items": num_items,
            "best_selling": best_selling,
            "sales_by_category": sales_by_category,
            "chart_labels": json.dumps(chart_labels),
            "chart_revenue": json.dumps(chart_revenue),
            "chart_orders": json.dumps(chart_orders),
        })
        return ctx


# ---------------------------------------------------------------------------
# Product management
# ---------------------------------------------------------------------------

class ProductListView(HRRequiredMixin, ListView):
    model = Product
    template_name = "admin_panel/product_list.html"
    context_object_name = "products"
    paginate_by = 10

    def get_queryset(self):
        qs = Product.objects.select_related("category").all()
        q = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "").strip()
        if q:
            qs = qs.filter(name__icontains=q)
        if category:
            qs = qs.filter(category__id=category)
        return qs.order_by("-created_at")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["categories"] = Category.objects.all().order_by("name")
        ctx["current_q"] = self.request.GET.get("q", "")
        ctx["current_category"] = self.request.GET.get("category", "")
        return ctx


class ProductDetailView(HRRequiredMixin, DetailView):
    model = Product
    template_name = "admin_panel/product_detail.html"
    context_object_name = "product"


class ProductCreateView(HRRequiredMixin, CreateView):
    model = Product
    form_class = ProductForm
    template_name = "admin_panel/product_form.html"
    success_url = reverse_lazy("admin_panel:product_list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.POST:
            ctx["image_formset"] = ProductImageFormSet(self.request.POST, self.request.FILES)
        else:
            ctx["image_formset"] = ProductImageFormSet()
        return ctx

    def form_valid(self, form):
        ctx = self.get_context_data()
        image_formset = ctx["image_formset"]
        if form.is_valid() and image_formset.is_valid():
            self.object = form.save()
            image_formset.instance = self.object
            image_formset.save()
            messages.success(self.request, f"Product '{self.object.name}' created successfully.")
            return redirect(self.success_url)
        # Re-render with errors
        return self.render_to_response(self.get_context_data(form=form))


class ProductUpdateView(HRRequiredMixin, UpdateView):
    model = Product
    form_class = ProductForm
    template_name = "admin_panel/product_form.html"
    success_url = reverse_lazy("admin_panel:product_list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if self.request.POST:
            ctx["image_formset"] = ProductImageFormSet(self.request.POST, self.request.FILES, instance=self.object)
        else:
            ctx["image_formset"] = ProductImageFormSet(instance=self.object)
        return ctx

    def form_valid(self, form):
        ctx = self.get_context_data()
        image_formset = ctx["image_formset"]
        if form.is_valid() and image_formset.is_valid():
            self.object = form.save()
            image_formset.instance = self.object
            image_formset.save()
            messages.success(self.request, f"Product '{self.object.name}' updated successfully.")
            return redirect(self.success_url)
        return self.render_to_response(self.get_context_data(form=form))


class ProductDeleteView(HRRequiredMixin, DeleteView):
    model = Product
    template_name = "admin_panel/product_confirm_delete.html"
    success_url = reverse_lazy("admin_panel:product_list")

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        messages.success(request, f"Product '{obj.name}' deleted.")
        return super().delete(request, *args, **kwargs)


# ---------------------------------------------------------------------------
# Category management
# ---------------------------------------------------------------------------

class CategoryListView(HRRequiredMixin, ListView):
    model = Category
    template_name = "admin_panel/category_list.html"
    context_object_name = "categories"
    paginate_by = 20

    def get_queryset(self):
        return Category.objects.annotate(product_count=Count("products")).order_by("name")


class CategoryCreateView(HRRequiredMixin, CreateView):
    model = Category
    form_class = CategoryForm
    template_name = "admin_panel/category_form.html"
    success_url = reverse_lazy("admin_panel:category_list")

    def form_valid(self, form):
        messages.success(self.request, f"Category '{form.instance.name}' created.")
        return super().form_valid(form)


class CategoryUpdateView(HRRequiredMixin, UpdateView):
    model = Category
    form_class = CategoryForm
    template_name = "admin_panel/category_form.html"
    success_url = reverse_lazy("admin_panel:category_list")

    def form_valid(self, form):
        messages.success(self.request, f"Category '{form.instance.name}' updated.")
        return super().form_valid(form)


class CategoryDeleteView(HRRequiredMixin, DeleteView):
    model = Category
    template_name = "admin_panel/category_confirm_delete.html"
    success_url = reverse_lazy("admin_panel:category_list")

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        messages.success(request, f"Category '{obj.name}' deleted.")
        return super().delete(request, *args, **kwargs)


# ---------------------------------------------------------------------------
# Admin Profile management
# ---------------------------------------------------------------------------

from django.contrib.auth import get_user_model
from django import forms as django_forms

User = get_user_model()


class AdminProfileForm(django_forms.ModelForm):
    """Form for creating/editing admin/HR profiles."""

    password = django_forms.CharField(
        required=False,
        widget=django_forms.PasswordInput(attrs={"class": "form-control", "placeholder": "Leave blank to keep current"}),
        help_text="Required when creating a new profile.",
    )
    password2 = django_forms.CharField(
        required=False,
        widget=django_forms.PasswordInput(attrs={"class": "form-control", "placeholder": "Confirm password"}),
    )

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "role", "is_active", "is_staff"]
        widgets = {
            "email": django_forms.EmailInput(attrs={"class": "form-control"}),
            "first_name": django_forms.TextInput(attrs={"class": "form-control"}),
            "last_name": django_forms.TextInput(attrs={"class": "form-control"}),
            "role": django_forms.Select(attrs={"class": "form-select"}),
            "is_active": django_forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "is_staff": django_forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # On edit, password is optional
        if self.instance and self.instance.pk:
            self.fields["password"].required = False
        else:
            self.fields["password"].required = True

    def clean(self):
        cleaned = super().clean()
        pw = cleaned.get("password")
        pw2 = cleaned.get("password2")
        if pw or pw2:
            if pw != pw2:
                raise django_forms.ValidationError({"password2": "Passwords do not match."})
            if pw and len(pw) < 8:
                raise django_forms.ValidationError({"password": "Password must be at least 8 characters."})
        if not self.instance.pk and not pw:
            raise django_forms.ValidationError({"password": "Password is required for new profiles."})
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        pw = self.cleaned_data.get("password")
        if pw:
            user.set_password(pw)
        if commit:
            user.save()
        return user


class AdminProfileListView(HRRequiredMixin, ListView):
    """List all admin/HR/manager profiles."""

    model = User
    template_name = "admin_panel/admin_profile_list.html"
    context_object_name = "profiles"
    paginate_by = 20

    def get_queryset(self):
        # Show users who are staff, superusers, have admin/manager role, or belong to HR group
        from django.contrib.auth.models import Group
        hr_group = Group.objects.filter(name="HR").first()
        qs = User.objects.filter(
            Q(is_staff=True) | Q(is_superuser=True) | Q(role__in=["admin", "manager"])
        )
        if hr_group:
            qs = qs | User.objects.filter(groups=hr_group)
        return qs.order_by("-date_joined").distinct()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Pending profiles = inactive staff/admin users
        ctx["pending_count"] = User.objects.filter(
            is_active=False, is_staff=True
        ).count()
        return ctx


class AdminProfileCreateView(HRRequiredMixin, CreateView):
    model = User
    form_class = AdminProfileForm
    template_name = "admin_panel/admin_profile_form.html"
    success_url = reverse_lazy("admin_panel:admin_profile_list")

    def form_valid(self, form):
        # Set email verified for admin profiles
        user = form.save(commit=False)
        user.is_email_verified = True
        user.save()
        messages.success(self.request, f"Admin profile '{user.email}' created successfully.")
        return redirect(self.success_url)


class AdminProfileUpdateView(HRRequiredMixin, UpdateView):
    model = User
    form_class = AdminProfileForm
    template_name = "admin_panel/admin_profile_form.html"
    success_url = reverse_lazy("admin_panel:admin_profile_list")

    def form_valid(self, form):
        user = form.save()
        messages.success(self.request, f"Admin profile '{user.email}' updated.")
        return redirect(self.success_url)


class AdminProfileDeleteView(HRRequiredMixin, DeleteView):
    model = User
    template_name = "admin_panel/admin_profile_confirm_delete.html"
    success_url = reverse_lazy("admin_panel:admin_profile_list")

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj == request.user:
            messages.error(request, "You cannot delete your own profile.")
            return redirect(self.success_url)
        messages.success(request, f"Admin profile '{obj.email}' deleted.")
        return super().delete(request, *args, **kwargs)


class AdminProfileToggleActiveView(HRRequiredMixin, View):
    """Toggle active/inactive status (accept/reject) of an admin profile."""

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        if user == request.user:
            messages.error(request, "You cannot deactivate your own profile.")
            return redirect("admin_panel:admin_profile_list")
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        status_text = "activated" if user.is_active else "deactivated"
        messages.success(request, f"Profile '{user.email}' {status_text}.")
        return redirect("admin_panel:admin_profile_list")