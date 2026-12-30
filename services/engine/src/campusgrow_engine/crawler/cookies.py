from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from loguru import logger

from campusgrow_engine.config import settings

_SAMESITE_MAP: dict[str, str] = {
    "strict": "Strict",
    "lax": "Lax",
    "none": "None",
    "no_restriction": "None",
    "unspecified": "Lax",
    "": "Lax",
}


def normalize_browser_cookies(raw_cookies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Konversi export JSON Cookie-Editor ke format cookies Playwright storage_state."""
    normalized: list[dict[str, Any]] = []
    for item in raw_cookies:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        domain = str(item.get("domain") or "").strip()
        if not name or not domain:
            continue

        value = "" if item.get("value") is None else str(item.get("value"))
        path = str(item.get("path") or "/")
        secure = bool(item.get("secure", False))
        http_only = bool(item.get("httpOnly", False))

        raw_same_site = str(item.get("sameSite") or "").strip().lower()
        same_site = _SAMESITE_MAP.get(raw_same_site, "Lax")
        # Playwright menolak sameSite="None" bila secure=False.
        if same_site == "None" and not secure:
            same_site = "Lax"

        is_session = bool(item.get("session", False))
        raw_expires = item.get("expirationDate", item.get("expires"))
        if is_session or raw_expires is None:
            expires = -1
        else:
            try:
                expires = float(raw_expires)
            except (TypeError, ValueError):
                expires = -1

        normalized.append(
            {
                "name": name,
                "value": value,
                "domain": domain,
                "path": path,
                "expires": expires,
                "httpOnly": http_only,
                "secure": secure,
                "sameSite": same_site,
            }
        )
    return normalized


def convert_cookies_payload_to_storage_state(payload: Any) -> dict[str, Any]:
    """Terima format Cookie-Editor list atau Playwright storage_state dict."""
    if isinstance(payload, dict) and isinstance(payload.get("cookies"), list):
        return {
            "cookies": normalize_browser_cookies(payload["cookies"]),
            "origins": payload.get("origins") if isinstance(payload.get("origins"), list) else [],
        }
    if isinstance(payload, list):
        return {
            "cookies": normalize_browser_cookies(payload),
            "origins": [],
        }
    raise ValueError(
        "Format cookie JSON tidak valid (harus list Cookie-Editor atau storage_state dict)."
    )


def write_storage_state(payload: Any, output_path: Path) -> int:
    """Simpan Playwright storage_state.json dan kembalikan jumlah cookie tersimpan."""
    state = convert_cookies_payload_to_storage_state(payload)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return len(state["cookies"])


def load_storage_state_if_available(path: Path | None) -> str | None:
    """Kembalikan path string bila file storage_state ada dan berisi cookie valid."""
    if path is None or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Gagal membaca file cookie {}: {}", path, exc)
        return None
    cookies = data.get("cookies") if isinstance(data, dict) else None
    if not isinstance(cookies, list) or not cookies:
        return None
    return str(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="campusgrow-import-cookies",
        description="Konversi export JSON Cookie-Editor ke Playwright storage_state.json lokal.",
    )
    parser.add_argument(
        "--platform",
        required=True,
        choices=["linkedin", "jobstreet", "wellfound", "instagram"],
        help="Target platform cookie.",
    )
    parser.add_argument(
        "--input",
        required=True,
        type=Path,
        help="Path file JSON hasil export Cookie-Editor.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Override path output storage_state.json.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.input.is_file():
        logger.error("File input cookie tidak ditemukan: {}", args.input)
        return 1
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    out_path = args.output or settings.storage_state_path_for(args.platform)
    if out_path is None:
        logger.error("Path output tidak tersedia untuk platform {}", args.platform)
        return 1
    count = write_storage_state(payload, out_path)
    print(json.dumps({"platform": args.platform, "output": str(out_path), "cookies": count}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
