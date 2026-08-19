from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User
from .models import Task


def make_user(username, role, manager=None, password="Str0ngPass!123"):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=password,
        role=role,
        manager=manager,
    )


class TaskRBACTestCase(APITestCase):
    def setUp(self):
        self.admin = make_user("admin1", User.Role.ADMIN)
        self.manager = make_user("manager1", User.Role.MANAGER)
        self.user1 = make_user("user1", User.Role.USER, manager=self.manager)
        self.user2 = make_user("user2", User.Role.USER, manager=self.manager)

        self.other_manager = make_user("manager2", User.Role.MANAGER)
        self.outsider = make_user("outsider1", User.Role.USER, manager=self.other_manager)

        self.task_user1 = Task.objects.create(
            title="User1 task", assigned_to=self.user1, created_by=self.user1
        )
        self.task_user2 = Task.objects.create(
            title="User2 task", assigned_to=self.user2, created_by=self.user2
        )
        self.task_outsider = Task.objects.create(
            title="Outsider task", assigned_to=self.outsider, created_by=self.outsider
        )

    def auth_as(self, user, password="Str0ngPass!123"):
        url = reverse("token_obtain_pair")
        response = self.client.post(url, {"username": user.username, "password": password})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")


class TaskListVisibilityTests(TaskRBACTestCase):
    def test_admin_sees_all_tasks(self):
        self.auth_as(self.admin)
        response = self.client.get(reverse("task-list"))
        self.assertEqual(response.data["count"], 3)

    def test_manager_sees_own_and_team_tasks_only(self):
        self.auth_as(self.manager)
        response = self.client.get(reverse("task-list"))
        titles = {t["title"] for t in response.data["results"]}
        self.assertSetEqual(titles, {"User1 task", "User2 task"})

    def test_user_sees_only_own_tasks(self):
        self.auth_as(self.user1)
        response = self.client.get(reverse("task-list"))
        titles = {t["title"] for t in response.data["results"]}
        self.assertSetEqual(titles, {"User1 task"})

    def test_unauthenticated_request_rejected(self):
        response = self.client.get(reverse("task-list"))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class TaskCreateTests(TaskRBACTestCase):
    def test_user_can_create_own_task_defaulting_assignment_to_self(self):
        self.auth_as(self.user1)
        response = self.client.post(reverse("task-list"), {"title": "New task"})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(response.data["assigned_to"], self.user1.id)

    def test_user_cannot_create_task_for_someone_else(self):
        self.auth_as(self.user1)
        response = self.client.post(
            reverse("task-list"), {"title": "Sneaky", "assigned_to": self.user2.id}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_manager_can_create_task_for_team_member(self):
        self.auth_as(self.manager)
        response = self.client.post(
            reverse("task-list"), {"title": "Team task", "assigned_to": self.user2.id}
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

    def test_manager_cannot_create_task_for_non_team_member(self):
        self.auth_as(self.manager)
        response = self.client.post(
            reverse("task-list"), {"title": "Cross-team", "assigned_to": self.outsider.id}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_can_create_task_for_anyone(self):
        self.auth_as(self.admin)
        response = self.client.post(
            reverse("task-list"), {"title": "Admin-assigned", "assigned_to": self.outsider.id}
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)


class TaskUpdateTests(TaskRBACTestCase):
    def test_owner_can_update_own_task(self):
        self.auth_as(self.user1)
        response = self.client.patch(
            reverse("task-detail", args=[self.task_user1.id]), {"status": "COMPLETED"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

    def test_user_cannot_update_someone_elses_task(self):
        self.auth_as(self.user1)
        response = self.client.patch(
            reverse("task-detail", args=[self.task_user2.id]), {"status": "COMPLETED"}
        )
        self.assertIn(response.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))

    def test_manager_can_update_team_members_task(self):
        self.auth_as(self.manager)
        response = self.client.patch(
            reverse("task-detail", args=[self.task_user2.id]), {"status": "IN_PROGRESS"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

    def test_manager_cannot_update_outsider_task(self):
        self.auth_as(self.manager)
        response = self.client.patch(
            reverse("task-detail", args=[self.task_outsider.id]), {"status": "IN_PROGRESS"}
        )
        self.assertIn(response.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))

    def test_admin_can_update_any_task(self):
        self.auth_as(self.admin)
        response = self.client.patch(
            reverse("task-detail", args=[self.task_outsider.id]), {"status": "COMPLETED"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)


class TaskDeleteTests(TaskRBACTestCase):
    def test_admin_can_delete_task(self):
        self.auth_as(self.admin)
        response = self.client.delete(reverse("task-detail", args=[self.task_user1.id]))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

    def test_manager_cannot_delete_team_task(self):
        self.auth_as(self.manager)
        response = self.client.delete(reverse("task-detail", args=[self.task_user1.id]))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_cannot_delete_own_task(self):
        self.auth_as(self.user1)
        response = self.client.delete(reverse("task-detail", args=[self.task_user1.id]))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
