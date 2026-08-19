from django.db.models import Q
from rest_framework import viewsets

from accounts.models import User
from .models import Task
from .permissions import TaskAccessPermission
from .serializers import TaskSerializer


class TaskViewSet(viewsets.ModelViewSet):
    """
    POST   /api/tasks/       -> Admin, Manager, User (scoped to self/team on assignment)
    GET    /api/tasks/       -> All roles, results filtered per role
    GET    /api/tasks/{id}/  -> Owner, their Manager, or Admin
    PUT    /api/tasks/{id}/  -> Owner, their Manager, or Admin
    PATCH  /api/tasks/{id}/  -> Owner, their Manager, or Admin
    DELETE /api/tasks/{id}/  -> Admin only
    """

    serializer_class = TaskSerializer
    permission_classes = [TaskAccessPermission]

    def get_queryset(self):
        user = self.request.user
        qs = Task.objects.select_related("assigned_to", "created_by")

        if user.role == User.Role.ADMIN:
            return qs
        if user.role == User.Role.MANAGER:
            return qs.filter(Q(assigned_to=user) | Q(assigned_to__manager=user))
        return qs.filter(assigned_to=user)

    def perform_create(self, serializer):
        # Default a task to the creator when no explicit assignee is given,
        # so a User can POST a task without specifying `assigned_to`.
        assigned_to = serializer.validated_data.get("assigned_to") or self.request.user
        serializer.save(created_by=self.request.user, assigned_to=assigned_to)
