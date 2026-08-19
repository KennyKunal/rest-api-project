from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User


class UserSerializer(serializers.ModelSerializer):
    """Read-oriented representation of a user, used for list/retrieve."""

    manager_username = serializers.CharField(source="manager.username", read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "manager",
            "manager_username",
            "is_active",
            "date_joined",
        ]
        read_only_fields = ["id", "date_joined"]


class RegisterSerializer(serializers.ModelSerializer):
    """
    Used exclusively by the Admin-only POST /api/register/ endpoint.
    Handles account creation *and* role/team assignment in one step.
    """

    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "password",
            "role",
            "manager",
        ]

    def validate(self, attrs):
        role = attrs.get("role", User.Role.USER)
        manager = attrs.get("manager")

        if role == User.Role.USER:
            if manager is None:
                raise serializers.ValidationError(
                    {"manager": "A User account must be assigned to a Manager."}
                )
            if manager.role != User.Role.MANAGER:
                raise serializers.ValidationError(
                    {"manager": "The assigned manager must be an account with the MANAGER role."}
                )
        elif role in (User.Role.MANAGER, User.Role.ADMIN) and manager is not None:
            raise serializers.ValidationError(
                {"manager": f"{role.title()} accounts must not have a manager assigned."}
            )

        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """
    Restricted serializer for self-service profile edits by Managers/Users.
    Deliberately excludes `role` and `manager` so nobody can self-promote
    or hop teams -- only an Admin (via UserSerializer) can change those.
    """

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Extends SimpleJWT's login serializer so the issued access token carries
    the user's role as a claim (handy for client-side routing/UI), and the
    login response body echoes back role/id/username alongside the tokens.
    """

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["username"] = user.username
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user_id"] = self.user.id
        data["username"] = self.user.username
        data["role"] = self.user.role
        return data
