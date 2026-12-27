"""Competition crawl orchestration, quick-paste, and keyword discovery."""

import hashlib
from collections.abc import Callable
from typing import Any

import httpx
from loguru import logger

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.competition_extractor import (
    evaluate_competition_gate,
    extract_competition_llm,
)
from campusgrow_engine.crawler.competition_fetcher import (
    fetch_page_content,
    search_competition_urls,
    select_followup_links,
)
from campusgrow_engine.crawler.competition_models import (
    CompetitionCrawlSummary,
    CompetitionGateResult,
)
from campusgrow_engine.crawler.policy import canonicalize_url, sha256_hex
from campusgrow_engine.crawler.repository import (
    enqueue_whatsapp_broadcast,
    is_competition_url_seen,
    record_seen_url,
    upsert_competition,
)
from campusgrow_engine.db import transaction


def _persist(
    result: CompetitionGateResult,
    *,
    url: str,
    source_id: int | None,
    keyword: str | None,
    pool,
    dry_run: bool,
) -> None:
    if dry_run:
        return
    if pool is None:
        raise RuntimeError("No database pool provided for non-dry-run")
    canonical = canonicalize_url(url)
    with transaction(pool) as conn:
        competition_id = None
        if result.should_save_competition and result.candidate:
            competition_id, _ = upsert_competition(
                conn,
                source_id=source_id,
                candidate=result.candidate,
                status=result.competition_status,
            )
        if result.should_queue_wa and competition_id:
            if not settings.wa_group_id:
                raise RuntimeError("WA_GROUP_ID is required to enqueue a broadcast")
            enqueue_whatsapp_broadcast(
                conn,
                competition_id=competition_id,
                target_group_id=settings.wa_group_id,
                delivery_mode=settings.wa_delivery_mode,
                rendered_message=result.rendered_wa_message or "",
            )
        record_seen_url(
            conn,
            url_hash=sha256_hex(canonical),
            canonical_url=canonical,
            source_id=source_id,
            decision=result.decision,
            rejection_reason=result.rejection_reason,
            target_type="competition",
            search_keyword=keyword,
        )


def process_competition_url(
    url: str,
    *,
    source_id: int | None = None,
    discovered_keyword: str | None = None,
    pool=None,
    dry_run: bool = False,
    http_client: httpx.Client | None = None,
    llm_client: Any = None,
    max_followup_hops: int = 2,
    on_result: Callable | None = None,
) -> CompetitionGateResult:
    canonical = canonicalize_url(url)
    if not dry_run and pool is not None:
        with transaction(pool) as conn:
            if is_competition_url_seen(conn, sha256_hex(canonical)):
                result = CompetitionGateResult(
                    decision="needs_review",
                    rejection_reason="URL already seen",
                    adjusted_confidence=0.0,
                )
                if on_result:
                    on_result(result)
                return result
    page = fetch_page_content(url, client=http_client)
    combined = page.text
    extraction = extract_competition_llm(
        combined,
        source_url=page.canonical_url,
        discovered_keyword=discovered_keyword,
        llm_client=llm_client,
        observed_links=page.links,
    )
    followups: list[str] = []
    if extraction.is_competition and (
        not extraction.deadline_at or not extraction.eligibility or not extraction.eligibility_quote
    ):
        followups = select_followup_links(page, max_links=max_followup_hops)
        for followup in followups:
            try:
                extra = fetch_page_content(followup, client=http_client)
                combined += "\n\n" + extra.text
            except Exception as exc:
                logger.warning("Competition follow-up fetch failed ({})", type(exc).__name__)
        if followups:
            extraction = extract_competition_llm(
                combined,
                source_url=page.canonical_url,
                discovered_keyword=discovered_keyword,
                llm_client=llm_client,
                observed_links=page.links,
            )
    result = evaluate_competition_gate(
        extraction,
        source_url=page.canonical_url,
        raw_text=combined,
        discovered_keyword=discovered_keyword,
        poster_url=page.poster_url,
        followup_urls=followups,
    )
    _persist(
        result,
        url=page.canonical_url,
        source_id=source_id,
        keyword=discovered_keyword,
        pool=pool,
        dry_run=dry_run,
    )
    if on_result:
        on_result(result)
    return result


def process_competition_text(
    raw_text: str,
    *,
    source_url: str | None = None,
    pool=None,
    dry_run: bool = False,
    llm_client: Any = None,
    force_draft: bool = True,
    on_result: Callable | None = None,
) -> CompetitionGateResult:
    source_url = (
        source_url or "manual://quick-paste/" + hashlib.sha256(raw_text.encode()).hexdigest()[:16]
    )
    extraction = extract_competition_llm(raw_text, source_url=source_url, llm_client=llm_client)
    result = evaluate_competition_gate(extraction, source_url=source_url, raw_text=raw_text)
    if force_draft and result.should_save_competition:
        result.competition_status = "draft"
        result.decision = "needs_review"
        result.should_queue_wa = False
        result.rendered_wa_message = None
    _persist(result, url=source_url, source_id=None, keyword=None, pool=pool, dry_run=dry_run)
    if on_result:
        on_result(result)
    return result


def run_competition_keyword(
    keyword: str,
    *,
    limit: int = 5,
    source_id: int | None = None,
    pool=None,
    dry_run: bool = False,
    http_client=None,
    llm_client=None,
    on_result=None,
) -> CompetitionCrawlSummary:
    summary = CompetitionCrawlSummary(mode="keyword")
    try:
        urls = search_competition_urls(keyword, limit=limit, client=http_client)
    except Exception as exc:
        summary.status, summary.error = "failed", f"{type(exc).__name__}: {exc}"
        logger.warning("Competition search failed ({})", type(exc).__name__)
        return summary
    for url in urls:
        try:
            result = process_competition_url(
                url,
                source_id=source_id,
                discovered_keyword=keyword,
                pool=pool,
                dry_run=dry_run,
                http_client=http_client,
                llm_client=llm_client,
                on_result=on_result,
            )
            summary.fetched += 1
            if result.competition_status == "published":
                summary.published += 1
                if result.candidate and len(summary.sample_titles) < 5:
                    summary.sample_titles.append(result.candidate.title)
                summary.wa_queued += int(result.should_queue_wa)
            elif result.competition_status == "draft":
                summary.draft += 1
            else:
                summary.rejected += 1
        except Exception as exc:
            summary.failed += 1
            logger.warning(
                "Competition URL failed host={} error={}", httpx.URL(url).host, type(exc).__name__
            )
            try:
                canonical = canonicalize_url(url)
                if not dry_run and pool:
                    with transaction(pool) as conn:
                        record_seen_url(
                            conn,
                            url_hash=sha256_hex(canonical),
                            canonical_url=canonical,
                            source_id=source_id,
                            decision="fetch_failed",
                            rejection_reason=f"{type(exc).__name__}: {str(exc)[:400]}",
                            target_type="competition",
                            search_keyword=keyword,
                        )
            except Exception:
                pass
    summary.status = (
        "partial_error"
        if summary.failed and summary.fetched
        else "failed"
        if summary.failed
        else "ok"
    )
    return summary
