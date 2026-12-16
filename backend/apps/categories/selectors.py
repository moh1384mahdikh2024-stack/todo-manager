from apps.categories.models import Category

class CategorySelector:

    @staticmethod
    def get_queryset(user):
        return Category.objects.select_related('owner').filter(owner=user)
