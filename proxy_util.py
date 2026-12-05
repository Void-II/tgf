import os
from urllib.parse import urlparse, unquote


def build_proxy():
    """PROXY_URL examples: socks5://user:pass@1.2.3.4:1080  |  socks5://1.2.3.4:1080
    Returns a Telethon proxy dict, or None if PROXY_URL is empty."""
    url = os.environ.get("PROXY_URL", "").strip()
    if not url:
        return None
    u = urlparse(url)
    scheme = u.scheme.lower().replace("socks5h", "socks5")
    if scheme not in ("socks5", "socks4", "http"):
        raise ValueError("PROXY_URL must start with socks5://, socks4:// or http://")
    return {
        "proxy_type": scheme,
        "addr": u.hostname,
        "port": u.port,
        "username": unquote(u.username) if u.username else None,
        "password": unquote(u.password) if u.password else None,
        "rdns": True,  # resolve DNS on the proxy side too
    }
