# Email verification disabled for normal users.
# from django.conf import settings
# from django.core import signing
#
# SALT = "accounts.email-verification"
#
#
# def make_email_token(user) -> str:
#     return signing.dumps({"uid": user.pk, "email": user.email}, salt=SALT)
#
#
# def read_email_token(token: str) -> dict:
#     """Raises signing.BadSignature / SignatureExpired if invalid."""
#     return signing.loads(
#         token, salt=SALT, max_age=getattr(settings, "EMAIL_VERIFICATION_MAX_AGE", 86400)
#     )
