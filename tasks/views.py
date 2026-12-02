from django.db.models import Q
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import permissions, viewsets

from accounts.permissions import TaskPermission

from .filters import TaskFilter
from .models import Task
from .serializers import TaskSerializer


@extend_schema_view(
    list=extend_schema(description="List tasks you can see. Supports filtering, search, ordering and pagination."),
)
class TaskViewSet(viewsets.ModelViewSet):
    """CRUD for tasks with role-based visibility."""

    serializer_class = TaskSerializer
    permission_classes = [permissions.IsAuthenticated, TaskPermission]
    filterset_class = TaskFilter
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "updated_at", "due_date", "priority", "status", "title"]
    ordering = ["-created_at", "-id"]

    def get_queryset(self):
        qs = Task.objects.select_related("owner", "assignee")
        user = self.request.user
        if user.is_manager_or_admin:
            return qs
        # Members only ever see tasks they own or are assigned to.
        return qs.filter(Q(owner=user) | Q(assignee=user))

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)
