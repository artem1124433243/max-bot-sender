import json
import urllib.request
from functools import lru_cache
from typing import Optional

PRIVATE_PREFIXES = ("127.", "10.", "192.168.", "169.254.", "0.", "::1", "fc", "fd")


def client_ip(headers, client_host: str = "") -> str:
    cloudflare = headers.get("cf-connecting-ip", "") if headers else ""
    if cloudflare:
        return cloudflare.strip()
    forwarded = headers.get("x-forwarded-for", "") if headers else ""
    if forwarded:
        return forwarded.split(",")[0].strip()
    real = headers.get("x-real-ip", "") if headers else ""
    if real:
        return real.strip()
    return (client_host or "").strip()


def _is_private(ip: str) -> bool:
    if not ip:
        return True
    if ip.startswith(PRIVATE_PREFIXES):
        return True
    if ip.startswith("172."):
        try:
            second = int(ip.split(".")[1])
            return 16 <= second <= 31
        except (IndexError, ValueError):
            return False
    return False


def mask_ip(ip: str) -> str:
    value = (ip or "").strip()
    if not value:
        return "неизвестно"
    if ":" in value:
        parts = value.split(":")
        return f"{parts[0]}:{parts[1] if len(parts) > 1 else ''}:*:*:*"
    parts = value.split(".")
    if len(parts) >= 2:
        return f"{parts[0]}.{parts[1]}.*.*.*"
    return "неизвестно"


@lru_cache(maxsize=512)
def lookup_city(ip: str) -> str:
    if _is_private(ip):
        return "Локальная сеть"
    try:
        url = f"http://ip-api.com/json/{ip}?fields=status,city,country&lang=ru"
        with urllib.request.urlopen(url, timeout=3) as response:
            data = json.loads(response.read().decode("utf-8"))
        if data.get("status") == "success":
            city = (data.get("city") or "").strip()
            country = (data.get("country") or "").strip()
            if city and country:
                return f"{city}, {country}"
            return city or country or "Не определён"
    except Exception:
        pass
    return "Не определён"


def describe(ip: str) -> dict:
    return {"ip_mask": mask_ip(ip), "city": lookup_city(ip)}
