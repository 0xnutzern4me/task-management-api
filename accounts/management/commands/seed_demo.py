"""Create demo users and sample tasks for local testing or a public demo."""

import os
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from tasks.models import Task

DEMO_USERS = [
    ("demo_admin", "admin@example.com", User.Role.ADMIN),
    ("demo_manager", "manager@example.com", User.Role.MANAGER),
    ("demo_member", "member@example.com", User.Role.MEMBER),
]


class Command(BaseCommand):
    help = "Create demo users (admin/manager/member) and sample tasks. Safe to run repeatedly."

    def handle(self, *args, **options):
        password = os.environ.get("DEMO_PASSWORD", "DemoPass-12345")
        users = {}
        for username, email, role in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": email, "role": role, "is_staff": role == User.Role.ADMIN},
            )
            if created:
                user.set_password(password)
                user.save()
            users[role] = user
            self.stdout.write(f"{'created' if created else 'exists '} {username} ({role})")

        if not Task.objects.filter(owner=users[User.Role.MANAGER]).exists():
            today = timezone.localdate()
            samples = [
                ("Write project proposal", Task.Status.IN_PROGRESS, Task.Priority.HIGH, 3),
                ("Review pull requests", Task.Status.TODO, Task.Priority.MEDIUM, 1),
                ("Update onboarding docs", Task.Status.TODO, Task.Priority.LOW, 10),
                ("Deploy v1.0 to staging", Task.Status.DONE, Task.Priority.HIGH, -2),
            ]
            for title, status, priority, days in samples:
                Task.objects.create(
                    title=title,
                    status=status,
                    priority=priority,
                    due_date=today + timedelta(days=days),
                    owner=users[User.Role.MANAGER],
                    assignee=users[User.Role.MEMBER],
                )
            self.stdout.write("created sample tasks")
        self.stdout.write(self.style.SUCCESS("Demo data ready."))
