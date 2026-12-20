from .models import Task,SubTask

class TaskSelector:

    @staticmethod
    def get_queryset(user):
        return Task.objects.select_related('owner','category').prefetch_related('subtasks').filter(owner=user)