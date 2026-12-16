from rest_framework.permissions import BasePermission

class IsOwner(BasePermission):
    def has_permission(self, request, view) -> bool:
        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        try:
            return obj.user == request.user
        except Exception:
            return obj.owner == request.user