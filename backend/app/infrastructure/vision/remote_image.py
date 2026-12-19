"""Reads a supplier's product photo, or page, from its public address.

The host is resolved once: the address checked is the address connected to, so a host whose DNS
changes between the two (rebinding) cannot reach this server's own network.
"""

import http.client
import ipaddress
import socket
import ssl
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Answer:
    status: int
    headers: http.client.HTTPMessage
    body: bytes


class _PinnedConnection(http.client.HTTPSConnection):
    """Connects to the address checked beforehand; the certificate is still checked for the host."""

    def __init__(self, host: str, address: str, timeout: float) -> None:
        self._tls = ssl.create_default_context()  # verifies the certificate and the host name
        super().__init__(host, 443, timeout=timeout, context=self._tls)
        self._address = address

    def connect(self) -> None:
        raw = socket.create_connection((self._address, 443), self.timeout)
        self.sock = self._tls.wrap_socket(raw, server_hostname=self.host)


def public_address(url: str) -> str | None:
    """The address to connect to: an https URL on port 443 whose host resolves only to public
    internet addresses. None otherwise. Raises OSError when the name cannot be resolved now."""

    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.port not in (None, 443):
        return None
    infos = socket.getaddrinfo(parts.hostname, 443, proto=socket.IPPROTO_TCP)
    addresses = [str(info[4][0]) for info in infos]
    if not addresses or not all(ipaddress.ip_address(a).is_global for a in addresses):
        return None
    return addresses[0]


def is_public_https(url: str) -> bool:
    return public_address(url) is not None


def get(url: str, limit: int, headers: dict[str, str], timeout: float) -> Answer | None:
    """One GET to the checked address, redirects not followed, at most limit + 1 bytes read.
    None when the address is not public; OSError when the site cannot be reached."""

    address = public_address(url)
    if address is None:
        return None
    parts = urlsplit(url)
    target = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    connection = _PinnedConnection(str(parts.hostname), address, timeout)
    try:
        connection.request("GET", target, headers=headers)
        response = connection.getresponse()
        return Answer(response.status, response.msg, response.read(limit + 1))
    except http.client.HTTPException as error:
        raise OSError(f"Unreadable answer: {error}") from error
    finally:
        connection.close()


def fetch_image(url: str, limit: int) -> bytes | None:
    """The file, or None when the address will never give one. Raises OSError to retry later."""

    answer = get(url, limit, {"User-Agent": "catalog-image-index"}, timeout=8)
    if answer is None:
        return None
    if answer.status >= 500 or answer.status == 429:
        raise OSError(f"The site answered {answer.status}.")
    if answer.status != 200:  # a redirect is not followed: its target was never checked
        return None
    return answer.body if len(answer.body) <= limit else None
