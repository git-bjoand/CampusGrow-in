"""Small deterministic legitimacy checks for crawler postings."""

import json
import re
from dataclasses import dataclass
from typing import Literal

import httpx

from campusgrow_engine.config import settings

Decision = Literal["valid", "needs_review", "rejected"]


@dataclass
class LegitimacyResult:
    decision: Decision
    risk_score: int
    confidence: int
    reasons: list[str]
    used_llm: bool


def check_legitimacy_deterministic(text: str, kind: str = "job") -> LegitimacyResult:
    content = text.lower()
    reasons: list[str] = []
    score = 0

    fee_pattern = r"\b(?:biaya admin|transfer|deposit|uang jaminan|registrasi berbayar|registration fee|administration fee|pay(?:ment)? required|upfront fee)\b"
    if re.search(fee_pattern, content) and kind in {"job", "internship", "competition"}:
        reasons.append("Posting asks for a fee, deposit, or money transfer.")
        score += 80

    shorteners = r"(?:https?://)?(?:www\.)?(?:bit\.ly|tinyurl\.com|s\.id|cutt\.ly)(?:/|\b)"
    if re.search(shorteners, content):
        reasons.append("Posting contains a URL shortener.")
        score += 30

    has_personal_contact = bool(re.search(r"\b(?:whatsapp|wa\.me)\b|\b08\d{7,13}\b", content))
    has_official_contact = bool(
        re.search(
            r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|https?://(?!(?:www\.)?(?:bit\.ly|tinyurl\.com|s\.id|cutt\.ly)(?:/|\b))[^\s/]+",
            content,
        )
    )
    if has_personal_contact and not has_official_contact:
        reasons.append("Application relies on personal WhatsApp or phone contact only.")
        score += 30

    if re.search(r"tanpa pengalaman", content) and re.search(
        r"gaji puluhan juta|penghasilan harian|daily income", content
    ):
        reasons.append("Pay claim is unrealistic for a no-experience posting.")
        score += 40

    score = min(score, 100)
    confidence = 100 - score
    decision: Decision = (
        "rejected" if confidence < 50 else "needs_review" if reasons or confidence < 90 else "valid"
    )
    return LegitimacyResult(decision, score, confidence, reasons, False)


def assess_legitimacy_with_llm(text: str, kind: str = "job") -> LegitimacyResult:
    fallback = check_legitimacy_deterministic(text, kind)
    if not settings.llm_enabled or not settings.llm_api_key or not settings.llm_base_url or not settings.llm_model:
        return fallback

    url = f"{settings.llm_base_url.rstrip('/')}/chat/completions"
    prompt = (
        "Assess this posting for legitimacy. Return only strict JSON with keys "
        '"decision" (valid, needs_review, rejected), "risk_score" (integer 0-100), '
        'and "reasons" (array of strings).\n'
        f"Kind: {kind}\nPosting: {text}"
    )
    try:
        response = httpx.post(
            url,
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json={"model": settings.llm_model, "messages": [{"role": "user", "content": prompt}], "temperature": 0},
            timeout=10,
        )
        response.raise_for_status()
        raw = response.json()["choices"][0]["message"]["content"]
        data = json.loads(raw)
        decision = data["decision"]
        score = data["risk_score"]
        reasons = data["reasons"]
        if decision not in {"valid", "needs_review", "rejected"} or type(score) is not int or not 0 <= score <= 100 or not isinstance(reasons, list) or not all(isinstance(item, str) for item in reasons):
            return fallback
        confidence = 100 - score
        decision = "rejected" if confidence < 50 or decision == "rejected" else "needs_review" if reasons or confidence < 90 else "valid"
        return LegitimacyResult(decision, score, confidence, reasons, True)
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        return fallback
