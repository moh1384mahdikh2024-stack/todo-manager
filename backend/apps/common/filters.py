import django_filters
from django.db.models import F


class NullsLastOrderingFilter(django_filters.OrderingFilter):

    def filter(self, qs, value):
        if not value:
            return qs

        ordering = []

        for field in value:
            descending = field.startswith('-')
            field_name = field.lstrip('-')

            if descending:
                ordering.append(
                    F(field_name).desc(nulls_last=True)
                )
            else:
                ordering.append(
                    F(field_name).asc(nulls_last=True)
                )

        return qs.order_by(*ordering)