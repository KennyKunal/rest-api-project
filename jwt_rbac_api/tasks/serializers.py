from rest_framework import serializers

from accounts.models import User
from .models import Task


class TaskSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(source="created_by.username", read_only=True, default=None)
    assigned_to_username = serializers.CharField(source="assigned_to.username", read_only=True)

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "status",
            "assigned_to",
            "assigned_to_username",
            "created_by",
            "created_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_by", "created_at", "updated_at"]
        extra_kwargs = {"assigned_to": {"required": False}}

    def validate_assigned_to(self, value):
        """
        Enforce team boundaries at write-time, mirroring the queryset
        filtering used for reads:
          - User        -> may only assign tasks to themselves.
          - Manager     -> may assign to themselves or their own team members.
          - Admin       -> unrestricted.
        """
        request = self.context["request"]
        actor = request.user

        if actor.role == User.Role.ADMIN:
            return value

        if actor.role == User.Role.MANAGER:
            if value.id == actor.id or value.manager_id == actor.id:
                return value
            raise serializers.ValidationError(
                "Managers can only assign tasks to themselves or their own team members."
            )

        # USER role
        if value.id != actor.id:
            raise serializers.ValidationError("Users can only create/assign tasks to themselves.")
        return value
