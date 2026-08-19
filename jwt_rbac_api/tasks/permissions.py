from rest_framework.permissions import SAFE_METHODS, BasePermission

from accounts.models import User


class TaskAccessPermission(BasePermission):
    """
    Implements the access matrix from the spec:

        Action    | Admin | Manager                | User
        ----------|-------|-------------------------|------------------
        list/view | all   | self + own team tasks   | own tasks only
        create    | yes   | yes (self/team)         | yes (self only)
        update    | any   | own/team tasks          | own tasks only
        delete    | yes   | no                      | no
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False

        if view.action == "destroy":
            # DELETE /api/tasks/{id}/ -> Admin only, per spec.
            return request.user.role == User.Role.ADMIN

        # create/list/retrieve/update all require *some* authenticated
        # role; fine-grained, per-object checks happen below and in the
        # queryset filtering on the view.
        return True

    def has_object_permission(self, request, view, obj):
        user = request.user

        if user.role == User.Role.ADMIN:
            return True

        if view.action == "destroy":
            return False  # already excluded above for non-admins, kept for safety

        is_own_task = obj.assigned_to_id == user.id
        is_team_task = user.role == User.Role.MANAGER and obj.assigned_to.manager_id == user.id

        if request.method in SAFE_METHODS:
            return is_own_task or is_team_task

        # Write access (update/partial_update)
        return is_own_task or is_team_task
