"""Block requests to private/internal networks (SSRF) for URL-based tools.

Every hostname is resolved and *all* its addresses must be public. Used for
the page URL and for every sub-request the headless browser makes.
"""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlsplit

from app.core.errors import AppError

ALLOWED_SCHEMES = {"http", "https"}
BLOCKED_HOSTNAMES = {"localhost", "metadata.google.internal"}


class BlockedUrlError(AppError):
    code = "url_not_allowed"


def _blocked(reason: str) -> BlockedUrlError:
    return BlockedUrlError(
        f"That web address can't be used ({reason}). Use a public http or https address."
    )


def check_public_url(url: str, *, resolve: bool = True) -> str:
    """Return the URL if it is a public http(s) address, else raise."""
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in ALLOWED_SCHEMES:
        raise _blocked("only http and https are allowed")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host:
        raise _blocked("there is no host name")
    if parts.username or parts.password:
        raise _blocked("addresses with passwords aren't allowed")
    if host in BLOCKED_HOSTNAMES or host.endswith((".localhost", ".internal", ".local")):
        raise _blocked("it points to a private network")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        if not literal.is_global:
            raise _blocked("it points to a private network")
        return url
    if not resolve:
        return url
    try:
        infos = socket.getaddrinfo(host, parts.port or (443 if parts.scheme == "https" else 80))
    except (socket.gaierror, UnicodeError):
        raise _blocked("the site couldn't be found") from None
    for info in infos:
        address = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        if not address.is_global:
            raise _blocked("it points to a private network")
    return url


def is_public_url(url: str) -> bool:
    try:
        check_public_url(url)
    except AppError:
        return False
    return True
