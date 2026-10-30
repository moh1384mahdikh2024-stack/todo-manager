from zoneinfo import available_timezones
import re
from django.core.exceptions import ValidationError


def validate_timezone(value):
    if value not in available_timezones():
        raise ValidationError("Invalid timezone.")

class StrongPasswordValidator:
    def validate(self, password, user=None):
        if not re.search(r"[A-Z]", password):
            raise ValidationError(
                "Password must contain at least one uppercase letter."
            )

        if not re.search(r"\d", password):
            raise ValidationError(
                "Password must contain at least one number."
            )

        if not re.search(r"[^A-Za-z0-9]", password):
            raise ValidationError(
                "Password must contain at least one special character."
            )

    def get_help_text(self):
        return (
            "Your password must contain at least one uppercase letter, "
            "one number, and one special character."
        )