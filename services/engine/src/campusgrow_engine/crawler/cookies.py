"""Safe storage and normalization for source browser cookies."""

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_COOKIES_DIR = Path("data/cookies")
_SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")


def cookies_path_for(slug: str, cookies_dir: Path = DEFAULT_COOKIES_DIR) -> Path:
    if not _SLUG.fullmatch(slug):
        raise ValueError("Invalid source slug")
    return cookies_dir / f"{slug}.json"


def normalize_cookies(raw: Any) -> list[dict[str, Any]]:
    if isinstance(raw, str):
        raw = json.loads(raw)
    if isinstance(raw, dict) and isinstance(raw.get("cookies"), list):
        raw = raw["cookies"]
    if not isinstance(raw, list):
        raise ValueError("Cookies must be a list or storage_state object")
    result = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        name, value = item.get("name"), item.get("value")
        domain, url = item.get("domain"), item.get("url")
        if not isinstance(name, str) or not name.strip() or not isinstance(value, str):
            continue
        if not (isinstance(domain, str) and domain or isinstance(url, str) and url):
            continue
        cookie = {"name": name, "value": value}
        cookie["domain" if isinstance(domain, str) and domain else "url"] = (
            domain if isinstance(domain, str) and domain else url
        )
        if isinstance(domain, str) and domain:
            cookie["path"] = item.get("path") or "/"
        elif item.get("path"):
            cookie["path"] = item["path"]
        cookie["httpOnly"] = bool(item.get("httpOnly", item.get("http_only", False)))
        cookie["secure"] = bool(item.get("secure", False))
        expires = item.get("expires", item.get("expirationDate"))
        try:
            if expires is not None and float(expires) > 0:
                cookie["expires"] = float(expires)
        except (TypeError, ValueError):
            pass
        same_site = str(item.get("sameSite", item.get("same_site", ""))).casefold()
        if same_site in {"strict", "lax"}:
            cookie["sameSite"] = same_site.title()
        elif same_site in {"none", "no_restriction"}:
            cookie["sameSite"] = "None"
        result.append(cookie)
    return result


def save_cookies(
    slug: str, raw: Any, *, cookies_dir: Path = DEFAULT_COOKIES_DIR
) -> dict[str, Any]:
    cookies = normalize_cookies(raw)
    path = cookies_path_for(slug, cookies_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    updated_at = datetime.now(UTC).isoformat()
    path.write_text(
        json.dumps({"cookies": cookies, "updated_at": updated_at}, indent=2), encoding="utf-8"
    )
    return {
        "slug": slug,
        "configured": True,
        "count": len(cookies),
        "updated_at": updated_at,
        "path": str(path),
    }


def load_cookies(path: Path) -> list[dict[str, Any]]:
    return normalize_cookies(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else []


def cookie_status(slug: str, *, cookies_dir: Path = DEFAULT_COOKIES_DIR) -> dict[str, Any]:
    path = cookies_path_for(slug, cookies_dir)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    cookies = normalize_cookies(data)
    return {
        "slug": slug,
        "configured": path.exists(),
        "count": len(cookies),
        "updated_at": data.get("updated_at") if isinstance(data, dict) else None,
    }


def delete_cookies(slug: str, *, cookies_dir: Path = DEFAULT_COOKIES_DIR) -> bool:
    path = cookies_path_for(slug, cookies_dir)
    if not path.exists():
        return False
    path.unlink()
    return True
