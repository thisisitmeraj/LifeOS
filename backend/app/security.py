import hmac
import os
from urllib.parse import urlsplit

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

TOKEN_ENVIRONMENT_VARIABLE = "LIFEOS_LOCAL_API_TOKEN"
TOKEN_HEADER = "X-LifeOS-Token"

ALLOWED_HOSTS = {"localhost", "127.0.0.1"}


class LocalSecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        host_header = request.headers.get("host", "")

        try:
            hostname = urlsplit(f"//{host_header}").hostname
        except ValueError:
            hostname = None

        if hostname not in ALLOWED_HOSTS:
            return JSONResponse(
                status_code=400,
                content={"detail": "Invalid Host header."},
            )

        expected_token = os.environ.get(TOKEN_ENVIRONMENT_VARIABLE)

        if not expected_token:
            return JSONResponse(
                status_code=503,
                content={"detail": "Local security configuration unavailable."},
            )

        supplied_token = request.headers.get(TOKEN_HEADER, "")

        if not hmac.compare_digest(supplied_token, expected_token):
            return JSONResponse(
                status_code=401,
                content={"detail": "Authentication required."},
            )

        return await call_next(request)
