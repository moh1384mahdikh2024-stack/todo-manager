import logging

from rest_framework.views import exception_handler
logger = logging.getLogger(__name__)

def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    request = context.get("request")
    view = context.get("view")

    if response is None:
        logger.exception(
            "Unexpected API exception",
            extra={
                "event": "api_unexpected_exception",
                "user_id" : request.user.pk if request and request.user.is_authenticated else None,
                "method" : request.method if request else None,
                "path" : request.path if request else None,
                "view": view.__class__.__name__ if view else None,
            }
        )
    return response