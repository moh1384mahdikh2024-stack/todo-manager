from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

from dateutil.utils import today
from django_filters.rest_framework import FilterSet
import django_filters
from apps.common.filters import NullsLastOrderingFilter

from .models import Task, Priority
from ..accounts.models import Profile


class TaskFilter(FilterSet):
    ordering = NullsLastOrderingFilter(
        fields=(
            'name',
            'priority',
            'status',
            'start_date',
            'due_date',
            'started_at',
            'canceled_at',
            'completed_at',
            'created_at'
        )
    )
    name = django_filters.CharFilter(field_name='name', lookup_expr='icontains')
    priority = django_filters.ChoiceFilter(choices=Priority.choices)
    status = django_filters.ChoiceFilter(choices=Task.Status.choices)
    category = django_filters.CharFilter(field_name='category__name', lookup_expr='exact')
    due_date = django_filters.ChoiceFilter(
        choices=[
            ('all', 'all'),
            ('today', 'today'),
            'this_week', 'this_week',
            ('two_weeks', 'two_weeks'),
            ('this_month', 'this_month'),
        ],
        method='filter_by_due_date',
    )

    class Meta:
        model = Task
        fields = []

    def filter_by_due_date(self, queryset, name, value):

        profile = self.request.user.profile
        user_tz = ZoneInfo(getattr(profile, 'timezone', 'UTC'))
        now = datetime.now().astimezone(user_tz)
        today_date = now.date()
        days_to_subtract = (today_date.weekday() - profile.start_weekday) % 7

        if value == 'today':
            start_date = today_date
            end_date = today_date + timedelta(days=1)
        elif value == 'this_week':
            start_date = today_date - timedelta(days=days_to_subtract)
            end_date = start_date + timedelta(days=7)
        elif value == 'two_weeks':
            start_date = today_date - timedelta(days=days_to_subtract)
            end_date = start_date + timedelta(days=14)
        elif value == 'this_month':
            start_date = today_date.replace(day=1)
            if today_date.month == 12:
                end_date = today_date.replace(
                    year=today_date.year + 1,
                    month=1,
                    day=1,
                )
            else:
                end_date = today_date.replace(
                    month=today_date.month + 1,
                    day=1,
                )
        else:
            return queryset

        start_datetime = datetime.combine(start_date, datetime.min.time(), tzinfo=user_tz)
        end_datetime = datetime.combine(end_date, datetime.min.time(), tzinfo=user_tz)

        return queryset.filter(
            due_date__gte=start_datetime.astimezone(ZoneInfo('UTC')),
            due_date__lt=end_datetime.astimezone(ZoneInfo('UTC')),
        )
