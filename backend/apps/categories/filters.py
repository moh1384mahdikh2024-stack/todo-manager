from django_filters import CharFilter
from django_filters.rest_framework import FilterSet
from .models import Category


class CategoryFilter(FilterSet):
    name = CharFilter(field_name="name", lookup_expr="icontains")

    class Meta:
        model = Category
        fields = []

