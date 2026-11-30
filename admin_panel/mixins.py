"""Reusable access-control mixins for the admin panel."""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied


class HRRequiredMixin(LoginRequiredMixin):
    """Require the user to be authenticated and belong to the 'HR' group or be a superuser.

    Unauthenticated users are redirected to the login page (handled by
    LoginRequiredMixin). Authenticated but unauthorized users receive a 403.
    """

    login_url = "/accounts/login/"
    redirect_field_name = "next"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not (request.user.is_superuser or request.user.groups.filter(name="HR").exists()):
            raise PermissionDenied("You do not have permission to access this page.")
        return super().dispatch(request, *args, **kwargs)