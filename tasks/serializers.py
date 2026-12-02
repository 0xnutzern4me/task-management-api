from django.utils import timezone
from rest_framework import serializers

from accounts.models import User

from .models import Task


class TaskSerializer(serializers.ModelSerializer):
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    assignee_username = serializers.CharField(source="assignee.username", read_only=True, default=None)

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "status",
            "priority",
            "due_date",
            "owner",
            "owner_username",
            "assignee",
            "assignee_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "owner", "created_at", "updated_at"]

    # ---- field-level validation ------------------------------------------- #
    def validate_title(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Title must be at least 3 characters long.")
        return value

    def validate_due_date(self, value):
        unchanged = self.instance is not None and value == self.instance.due_date
        if value is not None and not unchanged and value < timezone.localdate():
            raise serializers.ValidationError("Due date cannot be in the past.")
        return value

    # ---- object-level validation ------------------------------------------ #
    def validate(self, attrs):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        assignee = attrs.get("assignee")
        if user is not None and user.is_authenticated and not user.is_manager_or_admin:
            if assignee is not None and assignee != user:
                raise serializers.ValidationError({"assignee": "Members can only assign tasks to themselves."})
        return attrs
