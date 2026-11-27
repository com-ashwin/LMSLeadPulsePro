"""SSRF-safe URL validation blocking private, loopback, link-local, and metadata networks."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeURLError(ValueError):
    """Raised when a URL fails scheme, hostname, or IP network safety validation."""


_BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "169.254.169.254",
}


def _is_disallowed_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_public_http_url(raw_url: str, resolve_dns: bool = True) -> str:
    """
    Validate that a URL uses http/https, has a valid hostname, and does not
    target loopback, private, link-local, or cloud metadata IP addresses.
    """
    candidate = (raw_url or "").strip()
    if not candidate:
        raise UnsafeURLError("URL cannot be empty.")

    if "://" not in candidate:
        candidate = f"https://{candidate}"

    parsed = urlparse(candidate)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise UnsafeURLError(f"Disallowed URL scheme: {parsed.scheme!r}")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise UnsafeURLError("URL must contain a valid hostname.")

    if hostname in _BLOCKED_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal"):
        raise UnsafeURLError(f"Access to internal hostname {hostname!r} is blocked.")

    # Direct IP literal check
    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        literal_ip = None

    if literal_ip is not None:
        if _is_disallowed_ip(literal_ip):
            raise UnsafeURLError(f"Access to non-public IP {literal_ip} is blocked.")
        return parsed.geturl()

    if resolve_dns:
        port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
        try:
            addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
        except socket.gaierror as exc:
            raise UnsafeURLError(f"Could not resolve hostname {hostname!r}: {exc}") from exc

        if not addr_infos:
            raise UnsafeURLError(f"No DNS addresses resolved for {hostname!r}.")

        for _family, _socktype, _proto, _canonname, sockaddr in addr_infos:
            ip_str = sockaddr[0]
            # Strip IPv6 zone index if present
            ip_str = ip_str.split("%", 1)[0]
            ip_obj = ipaddress.ip_address(ip_str)
            if _is_disallowed_ip(ip_obj):
                raise UnsafeURLError(
                    f"Hostname {hostname!r} resolved to disallowed non-public IP {ip_obj}."
                )

    return parsed.geturl()
