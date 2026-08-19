from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from tasks.models import Task

DEMO_PASSWORD = "DemoPass!123"


class Command(BaseCommand):
    help = (
        "Seeds a sample Admin / Manager / User team structure plus a few "
        "tasks, so the API can be explored immediately without manual setup. "
        "Safe to re-run -- existing accounts are left untouched."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        admin, created = User.objects.get_or_create(
            username="admin",
            defaults={"email": "admin@example.com", "is_staff": True, "is_superuser": True},
        )
        if created:
            admin.set_password(DEMO_PASSWORD)
            admin.save()
        self.log(created, "Admin", admin.username)

        mgr_priya, created = User.objects.get_or_create(
            username="mgr_priya",
            defaults={"email": "priya@example.com", "role": User.Role.MANAGER},
        )
        if created:
            mgr_priya.set_password(DEMO_PASSWORD)
            mgr_priya.save()
        self.log(created, "Manager", mgr_priya.username)

        mgr_arjun, created = User.objects.get_or_create(
            username="mgr_arjun",
            defaults={"email": "arjun@example.com", "role": User.Role.MANAGER},
        )
        if created:
            mgr_arjun.set_password(DEMO_PASSWORD)
            mgr_arjun.save()
        self.log(created, "Manager", mgr_arjun.username)

        team = [
            ("user_ravi", "ravi@example.com", mgr_priya),
            ("user_neha", "neha@example.com", mgr_priya),
            ("user_kabir", "kabir@example.com", mgr_arjun),
        ]
        users = {}
        for username, email, manager in team:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": email, "role": User.Role.USER, "manager": manager},
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            users[username] = user
            self.log(created, "User", f"{username} (reports to {manager.username})")

        sample_tasks = [
            ("Prepare Q3 report", users["user_ravi"]),
            ("Fix login bug", users["user_ravi"]),
            ("Update onboarding docs", users["user_neha"]),
            ("Client demo prep", users["user_kabir"]),
        ]
        for title, assignee in sample_tasks:
            _, created = Task.objects.get_or_create(
                title=title, assigned_to=assignee, defaults={"created_by": assignee}
            )
            self.log(created, "Task", f'"{title}" -> {assignee.username}')

        self.stdout.write(self.style.SUCCESS("\nDemo team structure ready."))
        self.stdout.write(self.style.SUCCESS(f"All demo accounts share the password: {DEMO_PASSWORD}"))
        self.stdout.write(
            "\nTeam structure:\n"
            "  admin (ADMIN)\n"
            "  mgr_priya (MANAGER)\n"
            "    +-- user_ravi (USER)\n"
            "    +-- user_neha (USER)\n"
            "  mgr_arjun (MANAGER)\n"
            "    +-- user_kabir (USER)\n"
        )

    def log(self, created, kind, label):
        status = "created" if created else "already exists"
        self.stdout.write(f"  [{kind}] {label} -- {status}")
