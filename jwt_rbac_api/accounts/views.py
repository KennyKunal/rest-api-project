from django.db.models import Q
from rest_framework import generics, permissions, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import User
from .permissions import IsAdmin
from .serializers import (
    CustomTokenObtainPairSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    UserSerializer,
)


class CustomTokenObtainPairView(TokenObtainPairView):
    """POST /api/token/ -- login, returns access + refresh tokens (role-aware)."""

    serializer_class = CustomTokenObtainPairSerializer


class RegisterView(generics.CreateAPIView):
    """
    POST /api/register/  -- Admin only.

    Creates a Manager or User account (or another Admin) and, for User
    accounts, assigns them to a Manager -- implementing the team structure.
    """

    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [IsAdmin]


class UserViewSet(viewsets.ModelViewSet):
    """
    GET    /api/users/       -> Admin: everyone | Manager: self + own team | User: self only
    GET    /api/users/{id}/  -> same visibility rules, object-scoped
    PUT    /api/users/{id}/  -> Admin: any user, full fields
                                 Manager/User: own profile only, limited fields
    PATCH  /api/users/{id}/  -> same as PUT, partial

    Creation is intentionally NOT exposed here -- only Admins may create
    accounts, and they must do so through POST /api/register/ so that role
    and team assignment are validated together.
    """

    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    http_method_names = ["get", "put", "patch", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if user.role == User.Role.ADMIN:
            return User.objects.all().order_by("id")
        if user.role == User.Role.MANAGER:
            return User.objects.filter(Q(manager=user) | Q(id=user.id)).order_by("id")
        return User.objects.filter(id=user.id).order_by("id")

    def get_serializer_class(self):
        if self.action in ("update", "partial_update") and self.request.user.role != User.Role.ADMIN:
            return ProfileUpdateSerializer
        return UserSerializer

    def get_object(self):
        obj = super().get_object()
        user = self.request.user
        is_write = self.action in ("update", "partial_update")
        if is_write and user.role != User.Role.ADMIN and obj.id != user.id:
            raise PermissionDenied("You can only modify your own profile.")
        return obj
