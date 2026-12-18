"""Reads a supplier's product photo from its public address."""

import ipaddress
import socket
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def fetch_image(url: str, limit: int) -> bytes | None:
    """The file, or None when the address will never give one. Raises OSError to retry later."""

    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.port not in (None, 443):
        return None
    # The address comes from outside: never let it reach this server's own network.
    for info in socket.getaddrinfo(parts.hostname, 443, proto=socket.IPPROTO_TCP):
        if not ipaddress.ip_address(info[4][0]).is_global:
            return None
    request = Request(url, headers={"User-Agent": "catalog-image-index"})  # noqa: S310
    try:
        with build_opener(_NoRedirect).open(request, timeout=8) as response:
            content: bytes = response.read(limit + 1)
    except HTTPError as error:
        if error.code >= 500 or error.code == 429:
            raise
        return None
    return content if len(content) <= limit else None
