from django.core.validators import RegexValidator

validate_hex_color = RegexValidator(
    regex=r'^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$',
    message="Enter a valid HEX color.",
    code="invalid_hex_color",
)