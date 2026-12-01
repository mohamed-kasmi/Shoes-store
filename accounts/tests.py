import re

from django.core import mail
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import User

PW = "Str0ng-Pass-123"


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class AuthFlowTests(APITestCase):
    def register(self, email="a@test.com"):
        return self.client.post(reverse("accounts:register"), {
            "email": email, "first_name": "A", "last_name": "B",
            "password": PW, "password2": PW,
        })

    def test_full_flow(self):
        self.assertEqual(self.register().status_code, 201)
        # Email verification disabled for normal users.
        # self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(len(mail.outbox), 0)

        # Email verification disabled for normal users: login should work immediately.
        # r = self.client.post(reverse("accounts:login"), {"email": "a@test.com", "password": PW})
        # self.assertEqual(r.status_code, 401)
        #
        # link = re.search(r"https?://\S+", mail.outbox[0].body).group(0)
        # self.assertEqual(self.client.get(link).status_code, 200)

        r = self.client.post(reverse("accounts:login"), {"email": "a@test.com", "password": PW})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["user"]["role"], "customer")

    def test_customer_cannot_list_users(self):
        u = User.objects.create_user("c@test.com", PW, is_email_verified=True)
        self.client.force_authenticate(u)
        self.assertEqual(self.client.get(reverse("accounts:user-list")).status_code, 403)

    def test_admin_can_change_role(self):
        admin = User.objects.create_superuser("root@test.com", PW)
        u = User.objects.create_user("c@test.com", PW)
        self.client.force_authenticate(admin)
        r = self.client.patch(reverse("accounts:change-role", args=[u.pk]), {"role": "manager"})
        self.assertEqual(r.status_code, 200)
        u.refresh_from_db()
        self.assertEqual(u.role, "manager")
