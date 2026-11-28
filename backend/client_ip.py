"""Who is calling? The visitor's address behind the host's proxies, without trusting what a caller claims.

Behind a proxy (Render, Cloudflare) the connecting address is the proxy's, so every visitor
looks like the same person and rate limits are shared. Each proxy appends the address it saw
to X-Forwarded-For. A caller can add entries at the left, but never at the right, so the
visitor is the entry TRUSTED_PROXY_HOPS places from the right.

    TRUSTED_PROXY_HOPS=0 (default)  use the connecting address, as before
    TRUSTED_PROXY_HOPS=1            one proxy of ours in front (for example Render alone)
    TRUSTED_PROXY_HOPS=2            two in front (for example Cloudflare, then Render)

Set DEBUG_CLIENT_IP=1 for a while and open /debug/client-ip to see what your host sends.
"""
import ipaddress
import os

from starlette.requests import Request


def _hops() -> int:
    try:
        return max(0, int(os.getenv("TRUSTED_PROXY_HOPS", "0")))
    except ValueError:
        return 0


def _valid_ip(value: str) -> str | None:
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    hops = _hops()
    if hops == 0:
        return peer
    chain = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]
    if len(chain) < hops:
        return peer  # the chain is shorter than our proxies: something is off, do not guess
    return _valid_ip(chain[-hops]) or peer


def client_ip_key(request: Request) -> str:
    """The rate-limit key (slowapi calls this with the request)."""
    return client_ip(request)
