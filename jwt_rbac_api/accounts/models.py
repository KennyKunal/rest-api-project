from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """
    Custom user model with a `role` field driving role-based access control,
    and a self-referential `manager` FK that implements the team structure:

        Admin
          |-- creates --> Manager (no manager assigned)
          |-- creates --> User    (manager = some Manager)

    A Manager's "team" is simply User.objects.filter(manager=that_manager).
    """

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        MANAGER = "MANAGER", "Manager"
        USER = "USER", "User"

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.USER,
        help_text="Access level: ADMIN, MANAGER, or USER.",
    )
    manager = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="team_members",
        limit_choices_to={"role": Role.MANAGER},
        help_text="The Manager this account reports to. Only meaningful for USER role accounts.",
    )

    def __str__(self):
        return f"{self.username} ({self.role})"

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    @property
    def is_manager_role(self):
        return self.role == self.Role.MANAGER

    @property
    def is_user_role(self):
        return self.role == self.Role.USER
