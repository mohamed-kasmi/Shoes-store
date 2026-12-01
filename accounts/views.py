import logging

from django.contrib.auth import get_user_model
from django.core import signing
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

# from .emails import send_verification_email
from .permissions import IsAdmin
from .serializers import (
    ChangeRoleSerializer, EmailTokenObtainPairSerializer, LogoutSerializer,
    RegisterSerializer,  # ResendVerificationSerializer,
    UserSerializer,
)
# from .tokens import read_email_token

User = get_user_model()
log = logging.getLogger(__name__)


class ThrottledMixin:
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class RegisterView(ThrottledMixin, generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        # Email verification disabled for normal users.
        # try:
        #     send_verification_email(user)
        # except Exception:
        #     log.exception("Could not send verification email to %s", user.email)
        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])
        return Response(
            {"detail": "Account created. You can now log in."},
            status=status.HTTP_201_CREATED,
        )


# Email verification disabled for normal users.
# class VerifyEmailView(APIView):
#     permission_classes = [AllowAny]
#
#     def get(self, request):
#         token = request.query_params.get("token", "")
#         try:
#             data = read_email_token(token)
#         except signing.SignatureExpired:
#             return Response({"detail": "Link expired. Request a new one."}, status=400)
#         except signing.BadSignature:
#             return Response({"detail": "Invalid link."}, status=400)
#
#         user = get_object_or_404(User, pk=data["uid"], email=data["email"])
#         if not user.is_email_verified:
#             user.is_email_verified = True
#             user.save(update_fields=["is_email_verified"])
#         return Response({"detail": "Email confirmed. You can now log in."})
#
#
# class ResendVerificationView(ThrottledMixin, APIView):
#     permission_classes = [AllowAny]
#
#     def post(self, request):
#         s = ResendVerificationSerializer(data=request.data)
#         s.is_valid(raise_exception=True)
#         user = User.objects.filter(email__iexact=s.validated_data["email"]).first()
#         if user and not user.is_email_verified:
#             try:
#                 send_verification_email(user)
#             except Exception:
#                 log.exception("Resend failed for %s", user.email)
#         # Same answer either way -> no account enumeration.
#         return Response({"detail": "If the account exists and is unverified, an email was sent."})


class LoginView(ThrottledMixin, TokenObtainPairView):
    serializer_class = EmailTokenObtainPairSerializer


class LogoutView(APIView):
    def post(self, request):
        s = LogoutSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        try:
            RefreshToken(s.validated_data["refresh"]).blacklist()
        except TokenError:
            return Response({"detail": "Invalid token."}, status=400)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class UserListView(generics.ListAPIView):
    """Admin only: example of a role-protected endpoint."""
    queryset = User.objects.all().order_by("-date_joined")
    serializer_class = UserSerializer
    permission_classes = [IsAdmin]


class ChangeRoleView(APIView):
    permission_classes = [IsAdmin]

    def patch(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        s = ChangeRoleSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user.role = s.validated_data["role"]
        user.save(update_fields=["role"])
        return Response(UserSerializer(user).data)


# ---------------------------------------------------------------------------
# HTML page views (server-rendered)
# ---------------------------------------------------------------------------
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib import messages
from django.core.validators import validate_email
from django.core.exceptions import ValidationError


def home_page(request):
    """Simple e-commerce landing page for the shoes store."""
    return render(request, "accounts/home.html")


def login_page(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""

        try:
            validate_email(email)
        except ValidationError:
            messages.error(request, "Please enter a valid email address.")
            return render(request, "accounts/login.html")

        user = authenticate(request, username=email, password=password)
        if user is not None:
            # Email verification disabled for normal users.
            # if not user.is_email_verified:
            #     messages.error(
            #         request,
            #         "Please confirm your email address before logging in. "
            #         "Check your inbox (or resend the verification email).",
            #     )
            #     return render(request, "accounts/login.html")
            auth_login(request, user)
            # HR users / superusers go straight to the admin panel
            if user.is_superuser or user.groups.filter(name="HR").exists():
                return redirect("admin_panel:dashboard")
            return redirect("home")
        messages.error(request, "Invalid email or password.")

    return render(request, "accounts/login.html")


def register_page(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        first_name = (request.POST.get("first_name") or "").strip()
        last_name = (request.POST.get("last_name") or "").strip()
        password = request.POST.get("password") or ""
        password2 = request.POST.get("password2") or ""

        errors = []
        try:
            validate_email(email)
        except ValidationError:
            errors.append("Please enter a valid email address.")

        if User.objects.filter(email__iexact=email).exists():
            errors.append("A user with this email already exists.")

        if len(password) < 8:
            errors.append("Password must be at least 8 characters long.")

        if password != password2:
            errors.append("Passwords do not match.")

        if errors:
            for err in errors:
                messages.error(request, err)
            return render(request, "accounts/register.html")

        # Public signups are always normal customers (role = customer).
        user = User.objects.create_user(
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            role=User.Role.CUSTOMER,
            is_email_verified=True,  # Email verification disabled for normal users.
        )
        # Email verification disabled for normal users.
        # try:
        #     send_verification_email(user)
        # except Exception:
        #     log.exception("Could not send verification email to %s", user.email)

        messages.success(
            request,
            "Account created successfully! You can now sign in."
        )
        return redirect("login_page")

    return render(request, "accounts/register.html")


def logout_page(request):
    auth_logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("login_page")
