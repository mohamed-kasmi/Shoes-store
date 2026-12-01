# Email verification disabled for normal users.
# from django.conf import settings
# from django.core.mail import EmailMultiAlternatives
# from django.template.loader import render_to_string
# from django.urls import reverse
#
# from .tokens import make_email_token
#
#
# def send_verification_email(user):
#     token = make_email_token(user)
#     link = f"{settings.SITE_URL}{reverse('accounts:verify-email')}?token={token}"
#     ctx = {
#         "user": user,
#         "link": link,
#         "hours": getattr(settings, "EMAIL_VERIFICATION_MAX_AGE", 86400) // 3600,
#     }
#     msg = EmailMultiAlternatives(
#         subject="Confirm your email address",
#         body=render_to_string("accounts/emails/verify_email.txt", ctx),
#         to=[user.email],
#     )
#     msg.attach_alternative(render_to_string("accounts/emails/verify_email.html", ctx), "text/html")
#     msg.send(fail_silently=False)
