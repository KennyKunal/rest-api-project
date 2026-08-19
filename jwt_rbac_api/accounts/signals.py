import logging

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import User

logger = logging.getLogger(__name__)


@receiver(pre_save, sender=User)
def assign_default_role(sender, instance, **kwargs):
    """
    Bonus requirement: use signals to assign default roles.

    - Any user created without an explicit role defaults to USER.
    - Any account created as a Django superuser (via `createsuperuser`,
      which bypasses our serializers) is force-promoted to ADMIN so the
      RBAC rules stay consistent no matter how the account was made.
    """
    if not instance.role:
        instance.role = User.Role.USER

    if instance.is_superuser:
        instance.role = User.Role.ADMIN


@receiver(post_save, sender=User)
def log_user_creation(sender, instance, created, **kwargs):
    """Simple audit log whenever a new account is created."""
    if created:
        logger.info("New %s account created: %s (id=%s)", instance.role, instance.username, instance.pk)
