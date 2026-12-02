from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdmin(BasePermission):
    """Only users with the admin role."""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_admin_role)


class IsManagerOrAdmin(BasePermission):
    """Managers and admins."""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_manager_or_admin)


class TaskPermission(BasePermission):
    """
    Object-level rules for tasks.

    * admin / manager : full access to every task
    * member          : may read and update tasks they own or are assigned to,
                        but may only delete tasks they own
    """

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.is_manager_or_admin:
            return True
        is_owner = obj.owner_id == user.id
        is_assignee = obj.assignee_id == user.id
        if request.method in SAFE_METHODS:
            return is_owner or is_assignee
        if request.method == "DELETE":
            return is_owner
        return is_owner or is_assignee
