import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("eventora.api")

STATUS_CODES = {
    400: "validation_error",
    401: "unauthorized",
    403: "permission_denied",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    429: "throttled",
    500: "internal_error",
}


def custom_exception_handler(exc, context):
    request = context.get("request")
    request_id = getattr(request, "request_id", None)
    response = exception_handler(exc, context)

    if response is None:
        logger.exception(
            "unhandled_api_error",
            extra={
                "request_id": request_id,
                "method": getattr(request, "method", None),
                "path": getattr(request, "path", None),
                "status": 500,
            },
        )
        return Response(
            {
                "detail": "An unexpected error occurred. Please try again.",
                "code": "internal_error",
                "request_id": request_id,
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    errors = response.data if isinstance(response.data, dict) else {"detail": response.data}
    detail = errors.get("detail") if isinstance(errors, dict) else None
    if not detail:
        detail = "Validation failed." if response.status_code == 400 else "Request could not be completed."
    code = getattr(exc, "code", None)
    if not code and hasattr(exc, "get_codes"):
        codes = exc.get_codes()
        if isinstance(codes, dict):
            nested = next(iter(codes.values()), None)
            if isinstance(nested, (list, tuple)) and nested:
                code = nested[0]
            else:
                code = nested
        else:
            code = codes
    code = code or STATUS_CODES.get(response.status_code, "api_error")
    if response.status_code == 400 and code == "invalid":
        code = "validation_error"
    response.data = {
        "detail": str(detail),
        "code": code,
        "errors": errors,
        "request_id": request_id,
    }
    logger.warning(
        "api_error",
        extra={
            "request_id": request_id,
            "method": getattr(request, "method", None),
            "path": getattr(request, "path", None),
            "status": response.status_code,
        },
    )
    return response
