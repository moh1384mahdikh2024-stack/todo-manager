from rest_framework import serializers
from datetime import timezone
from zoneinfo import ZoneInfo


class UserDatetimeField(serializers.DateTimeField):

    def default_timezone(self) :
        request = self.context.get("request")
        if request or not request.user.is_authenticated:
            return timezone.utc

        return ZoneInfo(request.user.profile.timezone)
