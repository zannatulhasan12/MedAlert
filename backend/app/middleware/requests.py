"""Runs around every request: gives it a number, blocks other websites, and logs it."""

import logging
import secrets
import time
from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

from fastapi import Request, Response

from app.core.errors import error_response
from app.services.audit import current_request_id

logger = logging.getLogger("medalert")

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def comes_from_another_website(request: Request) -> bool:
    """Browsers add these headers by themselves, and a web page cannot fake them."""
    fetch_site = request.headers.get("sec-fetch-site")
    if fetch_site:
        return fetch_site not in ("same-origin", "none")
    origin = request.headers.get("origin")
    return origin is not None and urlsplit(origin).netloc != request.headers.get("host")


async def handle_request(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    request_id = secrets.token_hex(6)
    request.state.request_id = request_id
    current_request_id.set(request_id)
    started = time.perf_counter()

    if request.method not in SAFE_METHODS and comes_from_another_website(request):
        response: Response = error_response(
            request, 403, "wrong_website", "This request did not come from the MedAlert website."
        )
    else:
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("request=%s failed", request_id)
            response = error_response(request, 500, "server_error", "Something went wrong. Please try again.")

    milliseconds = (time.perf_counter() - started) * 1000
    logger.info(
        "request=%s %s %s %s %.0fms",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        milliseconds,
    )
    response.headers["X-Request-ID"] = request_id
    return response
