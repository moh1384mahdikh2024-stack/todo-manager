from rest_framework import serializers
from datetime import timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class UserDatetimeField(serializers.DateTimeField):

    def default_timezone(self):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return timezone.utc

        profile = getattr(request.user, "profile", None)

        if profile is None:
            return timezone.utc

        try:
            return ZoneInfo(profile.timezone)
        except ZoneInfoNotFoundError:
            return timezone.utc
