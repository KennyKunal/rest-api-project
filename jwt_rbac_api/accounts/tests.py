from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import User


def make_user(username, role, manager=None, password="Str0ngPass!123"):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=password,
        role=role,
        manager=manager,
    )


class BaseRoleTestCase(APITestCase):
    """Shared fixtures: one Admin, one Manager with two team Users, plus an outsider User."""

    def setUp(self):
        self.admin = make_user("admin1", User.Role.ADMIN)
        self.manager = make_user("manager1", User.Role.MANAGER)
        self.user1 = make_user("user1", User.Role.USER, manager=self.manager)
        self.user2 = make_user("user2", User.Role.USER, manager=self.manager)

        self.other_manager = make_user("manager2", User.Role.MANAGER)
        self.outsider = make_user("outsider1", User.Role.USER, manager=self.other_manager)

    def auth_as(self, user, password="Str0ngPass!123"):
        url = reverse("token_obtain_pair")
        response = self.client.post(url, {"username": user.username, "password": password})
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        return response.data


class LoginTests(BaseRoleTestCase):
    def test_login_returns_tokens_and_role_claim(self):
        data = self.auth_as(self.manager)
        self.assertIn("access", data)
        self.assertIn("refresh", data)
        self.assertEqual(data["role"], User.Role.MANAGER)
        self.assertEqual(data["username"], "manager1")

    def test_login_with_wrong_password_fails(self):
        url = reverse("token_obtain_pair")
        response = self.client.post(url, {"username": self.user1.username, "password": "wrong"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class RegistrationTests(BaseRoleTestCase):
    def test_admin_can_register_manager(self):
        self.auth_as(self.admin)
        url = reverse("register")
        payload = {
            "username": "newmanager",
            "email": "newmanager@example.com",
            "password": "Str0ngPass!123",
            "role": User.Role.MANAGER,
        }
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(User.objects.get(username="newmanager").role, User.Role.MANAGER)

    def test_admin_can_register_user_with_manager(self):
        self.auth_as(self.admin)
        url = reverse("register")
        payload = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "Str0ngPass!123",
            "role": User.Role.USER,
            "manager": self.manager.id,
        }
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(User.objects.get(username="newuser").manager_id, self.manager.id)

    def test_user_role_registration_requires_manager(self):
        self.auth_as(self.admin)
        url = reverse("register")
        payload = {
            "username": "orphanuser",
            "email": "orphan@example.com",
            "password": "Str0ngPass!123",
            "role": User.Role.USER,
        }
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("manager", response.data)

    def test_manager_cannot_register_users(self):
        self.auth_as(self.manager)
        url = reverse("register")
        payload = {
            "username": "blocked",
            "email": "blocked@example.com",
            "password": "Str0ngPass!123",
            "role": User.Role.USER,
            "manager": self.manager.id,
        }
        response = self.client.post(url, payload)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_regular_user_cannot_register_users(self):
        self.auth_as(self.user1)
        url = reverse("register")
        response = self.client.post(url, {"username": "x", "password": "Str0ngPass!123"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_cannot_register(self):
        url = reverse("register")
        response = self.client.post(url, {"username": "x", "password": "Str0ngPass!123"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class UserListVisibilityTests(BaseRoleTestCase):
    def test_admin_sees_all_users(self):
        self.auth_as(self.admin)
        response = self.client.get(reverse("user-list"))
        usernames = {u["username"] for u in response.data["results"]}
        self.assertSetEqual(
            usernames,
            {"admin1", "manager1", "user1", "user2", "manager2", "outsider1"},
        )

    def test_manager_sees_only_self_and_own_team(self):
        self.auth_as(self.manager)
        response = self.client.get(reverse("user-list"))
        usernames = {u["username"] for u in response.data["results"]}
        self.assertSetEqual(usernames, {"manager1", "user1", "user2"})
        self.assertNotIn("outsider1", usernames)

    def test_user_sees_only_self(self):
        self.auth_as(self.user1)
        response = self.client.get(reverse("user-list"))
        usernames = {u["username"] for u in response.data["results"]}
        self.assertSetEqual(usernames, {"user1"})

    def test_manager_cannot_view_another_managers_team_member(self):
        self.auth_as(self.manager)
        response = self.client.get(reverse("user-detail", args=[self.outsider.id]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class ProfileUpdateTests(BaseRoleTestCase):
    def test_user_can_update_own_profile(self):
        self.auth_as(self.user1)
        response = self.client.patch(
            reverse("user-detail", args=[self.user1.id]), {"first_name": "Alice"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.user1.refresh_from_db()
        self.assertEqual(self.user1.first_name, "Alice")

    def test_user_cannot_update_another_users_profile(self):
        self.auth_as(self.user1)
        response = self.client.patch(
            reverse("user-detail", args=[self.user2.id]), {"first_name": "Hacker"}
        )
        self.assertIn(response.status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))

    def test_user_cannot_self_promote_role(self):
        self.auth_as(self.user1)
        response = self.client.patch(
            reverse("user-detail", args=[self.user1.id]), {"role": User.Role.ADMIN}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user1.refresh_from_db()
        self.assertEqual(self.user1.role, User.Role.USER)  # ignored, not escalated

    def test_admin_can_update_any_user(self):
        self.auth_as(self.admin)
        response = self.client.patch(
            reverse("user-detail", args=[self.user1.id]), {"role": User.Role.MANAGER}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.user1.refresh_from_db()
        self.assertEqual(self.user1.role, User.Role.MANAGER)


class SignalDefaultRoleTests(APITestCase):
    def test_user_created_without_role_defaults_to_user(self):
        u = User.objects.create_user(username="norole", password="Str0ngPass!123")
        self.assertEqual(u.role, User.Role.USER)

    def test_superuser_is_forced_to_admin_role(self):
        su = User.objects.create_superuser(username="root", email="root@example.com", password="Str0ngPass!123")
        self.assertEqual(su.role, User.Role.ADMIN)
