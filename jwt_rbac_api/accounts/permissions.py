from rest_framework.permissions import BasePermission

from .models import User


class IsAdmin(BasePermission):
    """Grants access only to authenticated users with the ADMIN role."""

    message = "Only Admin users can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )


class IsManager(BasePermission):
    """Grants access only to authenticated users with the MANAGER role."""

    message = "Only Manager users can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.MANAGER
        )


class IsRegularUser(BasePermission):
    """Grants access only to authenticated users with the USER role."""

    message = "Only standard Users can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.USER
        )


class IsAdminOrManager(BasePermission):
    """Grants access to ADMIN or MANAGER role accounts."""

    message = "Only Admin or Manager users can perform this action."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in (User.Role.ADMIN, User.Role.MANAGER)
        )
