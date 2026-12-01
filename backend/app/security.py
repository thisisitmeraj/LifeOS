import hmac
import os

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

TOKEN_ENVIRONMENT_VARIABLE = "LIFEOS_LOCAL_API_TOKEN"
TOKEN_HEADER = "X-LifeOS-Token"

ALLOWED_HOSTS = {"localhost", "127.0.0.1"}


class LocalSecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        hosts = request.headers.getlist("host")
        hostname, separator, port = hosts[0].partition(":") if len(hosts) == 1 else ("", "", "")
        if hostname.lower() not in ALLOWED_HOSTS or (
            separator
            and not (
                port.isascii() and port.isdigit() and len(port) <= 5 and 1 <= int(port) <= 65535
            )
        ):
            return JSONResponse(
                status_code=400,
                content={"detail": "Invalid Host header."},
            )

        expected_token = os.environ.get(TOKEN_ENVIRONMENT_VARIABLE)

        if not expected_token or not expected_token.isascii():
            return JSONResponse(
                status_code=503,
                content={"detail": "Local security configuration unavailable."},
            )

        supplied_token = request.headers.get(TOKEN_HEADER, "")

        if not supplied_token.isascii() or not hmac.compare_digest(supplied_token, expected_token):
            return JSONResponse(
                status_code=401,
                content={"detail": "Authentication required."},
            )

        return await call_next(request)
