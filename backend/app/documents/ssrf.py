from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlparse, urljoin

from app.config import get_settings


BLOCKED_HOSTNAMES = {
    "localhost",
    "metadata",
    "metadata.google.internal",
    "instance-data",
}


@dataclass
class ResolvedTarget:
    url: str
    hostname: str
    ip: str
    port: int
    scheme: str


def _is_blocked_ip(ip: ipaddress._BaseAddress) -> bool:
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
        or ip in ipaddress.ip_network("169.254.0.0/16")
        or (isinstance(ip, ipaddress.IPv4Address) and ip in ipaddress.ip_network("100.64.0.0/10"))
    )


def validate_and_resolve(url: str) -> tuple[ResolvedTarget | None, str]:
    """Allow only http/https; resolve DNS; block private/loopback/link-local/metadata ranges."""
    try:
        parsed = urlparse(url)
    except Exception:  # noqa: BLE001
        return None, "Invalid URL"
    if parsed.scheme not in {"http", "https"}:
        return None, "Only http and https URLs are allowed"
    if not parsed.hostname:
        return None, "URL must include a hostname"
    host = parsed.hostname.lower()
    if host in BLOCKED_HOSTNAMES or host.endswith(".localhost"):
        return None, "Hostname is not allowed"
    # Reject literal blocked IPs in hostname
    try:
        literal = ipaddress.ip_address(host)
        if _is_blocked_ip(literal):
            return None, "Resolved address is not publicly routable"
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return None, "Could not resolve hostname"
    chosen_ip = None
    for info in infos:
        ip_str = info[4][0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if _is_blocked_ip(ip):
            return None, "Resolved address is not publicly routable"
        chosen_ip = ip_str
        break
    if chosen_ip is None:
        return None, "Could not resolve hostname"
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    return (
        ResolvedTarget(url=url, hostname=host, ip=chosen_ip, port=port, scheme=parsed.scheme),
        "ok",
    )


def safe_fetch(url: str) -> tuple[bytes | None, str, str | None]:
    """Fetch with DNS pin, redirect re-validation, size/timeout/content-type checks.

    Returns (body, content_type_or_error_code, warning).
    """
    import httpx

    settings = get_settings()
    current = url
    for _ in range(settings.max_redirects + 1):
        target, reason = validate_and_resolve(current)
        if target is None:
            return None, "ssrf_blocked", reason
        # Connect to resolved IP while sending original Host header (anti rebinding).
        parsed = urlparse(current)
        path = parsed.path or "/"
        if parsed.query:
            path = f"{path}?{parsed.query}"
        transport_url = f"{target.scheme}://{target.ip}:{target.port}{path}"
        try:
            with httpx.Client(
                follow_redirects=False,
                timeout=settings.page_fetch_timeout_s,
                headers={
                    "User-Agent": "AIAccessibilityNarrator/1.0 (local)",
                    "Host": target.hostname,
                },
                verify=True,
            ) as client:
                resp = client.get(transport_url)
        except Exception as exc:  # noqa: BLE001
            return None, "fetch_error", f"Failed to fetch page: {exc}"

        if resp.status_code in {301, 302, 303, 307, 308}:
            loc = resp.headers.get("location")
            if not loc:
                return None, "redirect_error", "Redirect without Location"
            current = urljoin(current, loc)
            continue

        if resp.status_code >= 400:
            return None, "http_error", f"HTTP {resp.status_code}"

        ctype = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
        if ctype and not any(
            ctype.startswith(t) for t in ("text/html", "application/xhtml", "text/plain", "application/xml")
        ):
            return None, "content_type", f"Unsupported content-type: {ctype or 'unknown'}"

        body = resp.content[: settings.max_page_bytes + 1]
        if len(body) > settings.max_page_bytes:
            return None, "too_large", "Response exceeds size cap"
        return body, ctype or "text/html", None

    return None, "redirect_limit", "Too many redirects"
