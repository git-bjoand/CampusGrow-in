from __future__ import annotations

import re

_INDONESIA_CUES = (
    "indonesia",
    "jakarta",
    "bandung",
    "surabaya",
    "yogyakarta",
    "jogja",
    "semarang",
    "medan",
    "makassar",
    "bogor",
    "depok",
    "tangerang",
    "bekasi",
    "malang",
    "bali",
    "denpasar",
    "palembang",
    "balikpapan",
    "wib",
    "wita",
    "wit",
    "magang",
    "lowongan",
)

_REMOTE_CUES = ("remote", "work from home", "wfh", "anywhere", "distributed")


def clean_text(text: str | None, max_chars: int = 16000) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    cleaned = cleaned.strip()
    if len(cleaned) > max_chars:
        return cleaned[:max_chars].rstrip()
    return cleaned


def infer_region_tags(
    location: str | None,
    text: str,
    existing_tags: list[str] | None = None,
) -> list[str]:
    tags: list[str] = []
    for tag in existing_tags or []:
        t = tag.strip().lower()
        if t and t not in tags:
            tags.append(t)

    haystack = f"{location or ''} {text[:1500]}".lower()
    if any(cue in haystack for cue in _INDONESIA_CUES):
        if "indonesia" not in tags:
            tags.append("indonesia")
    elif "global" not in tags:
        tags.append("global")

    if any(cue in haystack for cue in _REMOTE_CUES) and "remote" not in tags:
        tags.append("remote")

    return tags[:12]
