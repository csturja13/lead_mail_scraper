"""SSRF protection: only allow connections to public web servers.

The check happens twice:
1. validate_url() rejects bad URLs early (and every redirect target).
2. SafeAdapter checks the IP address again at the moment of connecting and
   connects to exactly that address. This stops "DNS rebinding", where a
   name gives a public IP during the check and a private one afterwards.
"""
import ipaddress
import socket
from urllib.parse import urlsplit

from requests.adapters import HTTPAdapter
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
from urllib3.exceptions import ConnectTimeoutError, NewConnectionError

from scraper.errors import BlockedURLError, FetchError

ALLOWED_PORTS = {80, 443}

# Addresses that look public but can lead to internal services.
EXTRA_BLOCKED = [
    ipaddress.ip_network("168.63.129.16/32"),  # Azure platform service
    ipaddress.ip_network("64:ff9b::/96"),      # NAT64 (can wrap private IPv4)
    ipaddress.ip_network("2002::/16"),         # 6to4 (same problem)
]


def is_public_ip(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    # is_global is False for localhost, private, link-local (which includes
    # the 169.254.169.254 cloud metadata address) and reserved ranges.
    if not ip.is_global or ip.is_multicast:
        return False
    return not any(ip in network for network in EXTRA_BLOCKED)


def resolve_public_ips(host: str, port: int) -> list[str]:
    """DNS lookup. Every returned address must be public."""
    try:
        results = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as error:
        raise FetchError(f"Could not resolve host: {host}") from error

    addresses = list(dict.fromkeys(result[4][0] for result in results))
    if not addresses or not all(is_public_ip(a) for a in addresses):
        raise BlockedURLError(f"Host is not a public address: {host}")
    return addresses


def validate_url(url: str) -> str:
    """Return the URL if it is safe to request, otherwise raise."""
    url = url.strip()
    if any(c.isspace() or not c.isprintable() or c == "\\" for c in url):
        raise BlockedURLError("URL contains spaces or invalid characters")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as error:
        raise BlockedURLError(f"Malformed URL: {url}") from error

    if parts.scheme not in ("http", "https"):
        raise BlockedURLError("Only http and https URLs are allowed")
    if not parts.hostname:
        raise BlockedURLError("URL has no host name")
    if parts.username or parts.password:
        raise BlockedURLError("URLs containing a username or password are not allowed")
    if port is None:
        port = 443 if parts.scheme == "https" else 80
    if port not in ALLOWED_PORTS:
        raise BlockedURLError(f"Port {port} is not allowed")

    resolve_public_ips(parts.hostname, port)
    return url


def _safe_socket(connection: HTTPConnection) -> socket.socket:
    """Resolve, check and connect to a checked IP address."""
    last_error = None
    for address in resolve_public_ips(connection.host, connection.port):
        try:
            return socket.create_connection(
                (address, connection.port), timeout=connection.timeout
            )
        except OSError as error:
            last_error = error
    if isinstance(last_error, TimeoutError):
        raise ConnectTimeoutError(connection, "Connection timed out")
    raise NewConnectionError(connection, f"Connection failed: {last_error}")


# _new_conn is the urllib3 method that opens the socket. The host name is
# left unchanged, so HTTPS certificates are still verified against it.
class _SafeHTTPConnection(HTTPConnection):
    def _new_conn(self):
        return _safe_socket(self)


class _SafeHTTPSConnection(HTTPSConnection):
    def _new_conn(self):
        return _safe_socket(self)


class _SafeHTTPPool(HTTPConnectionPool):
    ConnectionCls = _SafeHTTPConnection


class _SafeHTTPSPool(HTTPSConnectionPool):
    ConnectionCls = _SafeHTTPSConnection


class SafeAdapter(HTTPAdapter):
    """A requests adapter that uses the checked connections above."""

    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = {
            "http": _SafeHTTPPool,
            "https": _SafeHTTPSPool,
        }
