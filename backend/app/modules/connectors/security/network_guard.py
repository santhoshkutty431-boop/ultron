import ipaddress
import socket
from urllib.parse import urlparse
from typing import Optional, Tuple
import httpx
from httpcore._backends.auto import AutoBackend


class SSRFSecurityError(ValueError):
    """Raised when an external connector URL attempts to access restricted internal networks."""
    pass


class NetworkGuard:
    """
    Guards external network calls against SSRF (Server-Side Request Forgery),
    private network probing, and cloud metadata theft.
    """

    ALLOWED_SCHEMES = {"http", "https"}
    MAX_RESPONSE_BYTES = 5 * 1024 * 1024  # 5 MB
    DEFAULT_TIMEOUT_SECONDS = 10.0

    class _PinnedBackend(AutoBackend):
        def __init__(self, hostname: str, address: str):
            self.hostname = hostname.lower().rstrip(".")
            self.address = address

        async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
            if host.lower().rstrip(".") != self.hostname:
                raise SSRFSecurityError(f"Redirect or secondary host '{host}' is blocked by connector network policy.")
            return await super().connect_tcp(self.address, port, timeout, local_address, socket_options)

    @classmethod
    def client(cls, url: str, allow_local_dev: bool = False, timeout: float = 10.0) -> httpx.AsyncClient:
        """Create an HTTP client whose TCP resolver is pinned to the validated DNS answer."""
        _, address = cls.validate_url(url, allow_local_dev=allow_local_dev)
        hostname = urlparse(url).hostname or ""
        transport = httpx.AsyncHTTPTransport(retries=0, trust_env=False)
        transport._pool._network_backend = cls._PinnedBackend(hostname, address)
        return httpx.AsyncClient(transport=transport, timeout=timeout, follow_redirects=False, trust_env=False)

    @classmethod
    async def request(cls, client: httpx.AsyncClient, method: str, url: str, **kwargs) -> httpx.Response:
        request = client.build_request(method, url, **kwargs)
        response = await client.send(request, stream=True)
        try:
            if 300 <= response.status_code < 400 and response.headers.get("location"):
                raise SSRFSecurityError("Connector redirects are blocked by network policy.")
            body = bytearray()
            async for chunk in response.aiter_bytes():
                body.extend(chunk)
                if len(body) > cls.MAX_RESPONSE_BYTES:
                    raise SSRFSecurityError("Connector response exceeded the 5 MB limit.")
            return httpx.Response(response.status_code, headers=response.headers, content=bytes(body), request=request, extensions=response.extensions)
        finally:
            await response.aclose()

    @classmethod
    def validate_url(cls, url: str, allow_local_dev: bool = False) -> Tuple[str, str]:
        """
        Validates URL scheme, resolves hostname, and ensures IP address is not private
        or loopback unless explicit allow_local_dev flag is set for local testing.
        Returns (parsed_url_str, resolved_ip).
        """
        if not url or not isinstance(url, str):
            raise SSRFSecurityError("Connector URL must be a non-empty string.")

        parsed = urlparse(url.strip())
        if parsed.scheme.lower() not in cls.ALLOWED_SCHEMES:
            raise SSRFSecurityError(f"Prohibited URL scheme '{parsed.scheme}'. Only HTTP and HTTPS are permitted.")

        hostname = parsed.hostname
        if not hostname:
            raise SSRFSecurityError("Invalid URL: missing hostname.")
        if parsed.username is not None or parsed.password is not None:
            raise SSRFSecurityError("Credentials in connector URLs are prohibited; configure credentials in the connector settings.")

        # Disallow explicit localhost or metadata hostnames unless local dev allowed
        lower_host = hostname.lower()
        if lower_host in {"localhost", "127.0.0.1", "::1", "metadata.google.internal"} and not allow_local_dev:
            raise SSRFSecurityError(f"Access to local or cloud metadata host '{hostname}' is blocked by SSRF policy.")

        try:
            addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
            if not addr_info:
                raise SSRFSecurityError(f"Could not resolve hostname '{hostname}'.")
            addresses = list(dict.fromkeys(item[4][0] for item in addr_info))
            if not addresses:
                raise SSRFSecurityError(f"Could not resolve hostname '{hostname}'.")
        except socket.gaierror as e:
            raise SSRFSecurityError(f"DNS resolution failed for '{hostname}': {e}")
        for resolved_ip in addresses:
            ip_obj = ipaddress.ip_address(resolved_ip)
            checked_ip = getattr(ip_obj, "ipv4_mapped", None) or ip_obj
            if not allow_local_dev and (not checked_ip.is_global or checked_ip.is_private or checked_ip.is_loopback or checked_ip.is_link_local or checked_ip.is_multicast or checked_ip.is_reserved):
                raise SSRFSecurityError(f"Security restriction: IP address '{resolved_ip}' ({hostname}) belongs to a private or restricted network range.")
            if not allow_local_dev and str(checked_ip) == "169.254.169.254":
                raise SSRFSecurityError("Direct access to cloud instance metadata service (169.254.169.254) is forbidden.")

        return url, addresses[0]
