from rest_framework.permissions import BasePermission


def role_required(*roles):
    """Build a DRF permission class allowing only the given roles."""
    class _RolePermission(BasePermission):
        message = "You do not have the required role."

        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated and user.role in roles)

    _RolePermission.__name__ = "Role_" + "_".join(roles)
    return _RolePermission


IsAdmin = role_required("admin")
IsManager = role_required("manager")
IsAdminOrManager = role_required("admin", "manager")
IsCustomer = role_required("customer")
