"""Bounded public-only HTTP transport with DNS results pinned to connections."""

from dataclasses import dataclass, field
import gzip
import http.client
import ipaddress
import socket
import ssl
import time
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit


class FetchError(ValueError):
    """The request was invalid, unsafe, blocked, or unsuccessful."""


OPERATOR_DOMAINS = ("brandilite.com", "brandilite.co", "brandilite.co.uk")
PAID_API_HOSTS = (
    "api.dataforseo.com", "api.zyte.com", "api.openai.com",
    "api.anthropic.com", "generativelanguage.googleapis.com", "api.resend.com",
    "api.stripe.com", "api.firecrawl.dev", "api.nimbleway.com",
)


def normalize_evidence_url(value):
    """Normalize a public HTTP URL for comparison without resolving or fetching it."""
    if not isinstance(value, str) or len(value) > 8192 or any(ord(c) < 32 for c in value):
        raise FetchError("Invalid URL length or control character")
    try:
        parts = urlsplit(value)
    except ValueError as exc:
        raise FetchError("Malformed URL") from exc
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise FetchError("Only absolute http/https URLs are supported")
    if parts.username is not None or parts.password is not None:
        raise FetchError("Credentials in URLs are forbidden")
    try:
        host = parts.hostname.rstrip(".").encode("idna").decode("ascii").lower()
    except (ValueError, UnicodeError) as exc:
        raise FetchError("Invalid host encoding") from exc
    if "%" in host or "\\" in host or host in ("localhost", "localhost.localdomain"):
        raise FetchError("Invalid or local host")
    try:
        port = parts.port
    except ValueError as exc:
        raise FetchError("Invalid port") from exc
    if port is not None and port not in (80, 443):
        raise FetchError("Only standard HTTP ports 80 and 443 are permitted")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None  # Hostname, resolved and checked again by the transport.
    if literal is not None and not public_ip(str(literal)):
        raise FetchError("Non-public IP destinations are forbidden")
    if ":" in host:
        host = "[" + host + "]"
    scheme = parts.scheme.lower()
    default = 443 if scheme == "https" else 80
    netloc = host if port is None or port == default else f"{host}:{port}"
    path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
    return urlunsplit((scheme, netloc, path, parts.query, ""))


def normalize_url(value):
    """Validate a potential outbound destination, including redirect targets."""
    url = normalize_evidence_url(value)
    host = urlsplit(url).hostname
    if any(host == domain or host.endswith("." + domain) for domain in OPERATOR_DOMAINS):
        raise FetchError("Brandilite operator domains are excluded from free network requests")
    if host in PAID_API_HOSTS or host.endswith(".supabase.co"):
        raise FetchError("Paid/provider API destinations are excluded")
    return url


def public_ip(value):
    address = ipaddress.ip_address(value)
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return address.is_global and not address.is_multicast and not address.is_unspecified


def origin(url):
    parts = urlsplit(normalize_evidence_url(url))
    return urlunsplit((parts.scheme, parts.netloc, "", "", ""))


def in_scope(url, base):
    return origin(url) == origin(base)


def allowed_path(url):
    path = unquote(urlsplit(url).path).lower().replace("\\", "/")
    segments = set(path.split("/"))
    return not bool(segments & {"logout", "signout", "checkout", "cart", "wp-admin", "admin", "login", "signin", "api", "mcp", "auth"})


@dataclass
class Response:
    url: str
    status: int
    headers: dict
    body: bytes
    redirects: list = field(default_factory=list)


class PublicTransport:
    """Direct requests only: ignores proxy/cookie environment and uses no credentials.

    DNS is validated immediately before every hop; socket connection uses the selected
    validated address rather than asking the HTTP library to resolve the host again.
    HTTPS still verifies the original host using TLS SNI and the system trust store.
    """

    def __init__(self, timeout=15, delay=1.0, resolver=None, connector=None):
        self.timeout = timeout
        self.delay = max(0.0, delay)
        self.resolver = resolver or socket.getaddrinfo
        self.connector = connector or socket.create_connection
        self.last_request = 0.0

    def _addresses(self, host, port):
        records = self.resolver(host, port, type=socket.SOCK_STREAM)
        addresses = list(dict.fromkeys(row[4][0] for row in records))
        if not addresses or not all(public_ip(ip) for ip in addresses):
            raise FetchError("DNS returned a non-public address; mixed answers are blocked")
        return addresses

    def fetch(self, url, *, max_bytes=2 * 1024 * 1024, scope=None, hop_allowed=None):
        current = normalize_url(url)
        chain = []
        for _ in range(6):
            if scope and not in_scope(current, scope):
                raise FetchError("Cross-origin redirect or request is outside crawl scope")
            if not allowed_path(current):
                raise FetchError("Interactive/private API path is excluded")
            if hop_allowed and not hop_allowed(current):
                raise FetchError("Redirect or request is disallowed by robots.txt")
            parts = urlsplit(current)
            port = parts.port or (443 if parts.scheme == "https" else 80)
            addresses = self._addresses(parts.hostname, port)
            remaining = self.delay - (time.monotonic() - self.last_request)
            if remaining > 0:
                time.sleep(remaining)
            self.last_request = time.monotonic()
            connection = http.client.HTTPConnection(parts.hostname, port, timeout=self.timeout)
            try:
                # Inject the connected socket so HTTPConnection cannot resolve again.
                sock = self.connector((addresses[0], port), timeout=self.timeout)
                peer = sock.getpeername()[0]
                if not public_ip(peer) or ipaddress.ip_address(peer) != ipaddress.ip_address(addresses[0]):
                    sock.close()
                    raise FetchError("Connected peer differs from the validated public address")
                if parts.scheme == "https":
                    try:
                        sock = ssl.create_default_context().wrap_socket(sock, server_hostname=parts.hostname)
                    except Exception:
                        sock.close()
                        raise
                connection.sock = sock
                target = urlunsplit(("", "", parts.path or "/", parts.query, ""))
                connection.request("GET", target, headers={
                    "User-Agent": "BrandiliteAudit/0.1 (+local user-directed SEO audit)",
                    "Accept": "text/html,application/xhtml+xml,application/xml,text/plain;q=0.9,*/*;q=0.1",
                    "Accept-Encoding": "identity", "Accept-Language": "en", "Connection": "close",
                })
                result = connection.getresponse()
                headers = {}
                for key, value in result.getheaders():
                    key = key.lower()
                    if key in {"content-type", "content-length", "content-encoding", "x-robots-tag", "location", "link", "last-modified", "cache-control", "retry-after"}:
                        headers[key] = headers[key] + ", " + value if key in headers else value
                if result.status in (301, 302, 303, 307, 308):
                    location = headers.get("location")
                    if not location:
                        raise FetchError("Redirect lacks Location")
                    following = normalize_url(urljoin(current, location))
                    chain.append({"url": current, "status": result.status, "location": following})
                    if following in {item["url"] for item in chain}:
                        raise FetchError("Redirect loop")
                    current = following
                    continue
                length = headers.get("content-length")
                if length and int(length) > max_bytes:
                    raise FetchError("Response exceeds configured byte limit")
                body = result.read(max_bytes + 1)
                if len(body) > max_bytes:
                    raise FetchError("Response exceeds configured byte limit")
                encoding = headers.get("content-encoding", "").lower()
                if encoding == "gzip":
                    body = bounded_gzip(body, max_bytes)
                elif encoding not in ("", "identity"):
                    raise FetchError("Unsupported HTTP content encoding")
                return Response(current, result.status, headers, body, chain)
            except (OSError, http.client.HTTPException, ValueError) as exc:
                if isinstance(exc, FetchError):
                    raise
                raise FetchError(f"HTTP request failed: {type(exc).__name__}: {exc}") from exc
            finally:
                connection.close()
        raise FetchError("Redirect limit exceeded")


def bounded_gzip(data, limit):
    import io
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as handle:
            value = handle.read(limit + 1)
    except (OSError, EOFError) as exc:
        raise FetchError("Invalid gzip body") from exc
    if len(value) > limit:
        raise FetchError("Expanded gzip exceeds configured byte limit")
    return value
