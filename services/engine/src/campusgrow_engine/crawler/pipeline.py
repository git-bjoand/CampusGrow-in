from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from loguru import logger
from psycopg_pool import ConnectionPool

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.adapters import build_adapter
from campusgrow_engine.crawler.cleaner import clean_text
from campusgrow_engine.crawler.extractor import OpportunityExtractor
from campusgrow_engine.crawler.fetcher import HttpFetcher
from campusgrow_engine.crawler.gate import (
    evaluate_competition_gate,
    render_wa_broadcast_message,
)
from campusgrow_engine.crawler.playwright_fetcher import PlaywrightFetcher, is_instagram_url
from campusgrow_engine.crawler.repository import CrawlerRepository
from campusgrow_engine.crawler.schemas import (
    CompetitionExtraction,
    CrawlFailureItem,
    CrawlRunSummary,
    CrawlSourceConfig,
    DiscoveredCandidate,
    FetchedDocument,
    GateDecision,
    TargetType,
)
from campusgrow_engine.crawler.url_utils import (
    canonicalize_url,
    hash_content,
    hash_url,
    is_http_url,
)
from campusgrow_engine.db import open_pool, pg_try_advisory_lock, transaction

_CRAWLER_ADVISORY_LOCK_KEY = 20260401


def _process_job_candidate(
    *,
    cand: DiscoveredCandidate,
    fetcher: HttpFetcher,
    extractor: OpportunityExtractor,
    repo: CrawlerRepository,
    summary: CrawlRunSummary,
) -> None:
    if cand.raw_item is not None:
        job = extractor.extract_job_from_raw_item(cand.raw_item, cand.canonical_url)
    else:
        doc = fetcher.fetch(cand.canonical_url)
        if not doc.ok:
            reason = doc.blocked_reason or doc.error or "empty_content"
            summary.fetch_failed += 1
            summary.failed_items.append(
                CrawlFailureItem(
                    source=cand.source_slug,
                    url=cand.canonical_url,
                    stage="fetch",
                    reason=reason,
                )
            )
            repo.upsert_seen_url(
                url_hash=cand.url_hash,
                canonical_url=cand.canonical_url,
                source_id=cand.source_id,
                target_type="job",
                search_keyword=cand.discovered_keyword,
                decision="fetch_failed",
                rejection_reason=reason,
            )
            return
        job = extractor.extract_job_from_document(doc, cand.platform_origin)

    if not job.is_job:
        repo.upsert_seen_url(
            url_hash=cand.url_hash,
            canonical_url=cand.canonical_url,
            source_id=cand.source_id,
            target_type="job",
            search_keyword=cand.discovered_keyword,
            decision="rejected_not_opportunity",
            rejection_reason="Konten bukan lowongan kerja/magang.",
        )
        return

    if job.valid_until is not None and job.valid_until <= datetime.now(tz=UTC):
        repo.upsert_seen_url(
            url_hash=cand.url_hash,
            canonical_url=cand.canonical_url,
            source_id=cand.source_id,
            target_type="job",
            search_keyword=cand.discovered_keyword,
            decision="rejected_expired",
            rejection_reason="Lowongan sudah melewati valid_until.",
        )
        return

    c_hash = hash_content(f"{job.title}\n{job.company}\n{job.summary_content}")
    embedding = extractor.embed_text(f"{job.title} {job.company} {' '.join(job.tags)} {job.summary_content}")
    repo.upsert_job(
        source_id=cand.source_id,
        source_url=cand.canonical_url,
        content_hash=c_hash,
        job=job,
        embedding=embedding,
    )
    repo.upsert_seen_url(
        url_hash=cand.url_hash,
        canonical_url=cand.canonical_url,
        source_id=cand.source_id,
        target_type="job",
        search_keyword=cand.discovered_keyword,
        decision="accepted",
    )
    summary.jobs_upserted += 1


def _save_instagram_pending_draft(
    *,
    cand: DiscoveredCandidate,
    repo: CrawlerRepository,
    summary: CrawlRunSummary,
    reason: str,
) -> None:
    title = (cand.title_hint or "Lomba Instagram (Menunggu Quick-Paste)").strip()[:200]
    snippet = clean_text(cand.snippet_hint or "")
    content = snippet or "Postingan Instagram ditemukan; lengkapi caption via Quick-Paste /admin."
    comp = CompetitionExtraction(
        is_competition=True,
        title=title,
        category="umum",
        tags=["instagram", "lomba"],
        eligibility="Menunggu verifikasi caption via Quick-Paste /admin",
        eligibility_quote=snippet[:300] if snippet else None,
        campus_eligible=False,
        ai_confidence=0.50,
        summary_content=content[:3000],
    )
    gate = GateDecision(
        competition_status="draft",
        seen_decision="needs_review",
        reason=reason,
        queue_wa_broadcast=False,
    )
    c_hash = hash_content(f"{comp.title}\n{cand.canonical_url}\n{comp.summary_content}")
    repo.upsert_competition(
        source_id=cand.source_id,
        source_url=cand.canonical_url,
        content_hash=c_hash,
        discovered_keyword=cand.discovered_keyword,
        comp=comp,
        gate=gate,
        embedding=None,
    )
    repo.upsert_seen_url(
        url_hash=cand.url_hash,
        canonical_url=cand.canonical_url,
        source_id=cand.source_id,
        target_type="competition",
        search_keyword=cand.discovered_keyword,
        decision="needs_review",
        rejection_reason=reason,
    )
    summary.competitions_draft += 1


def _process_competition_candidate(
    *,
    cand: DiscoveredCandidate,
    fetcher: HttpFetcher,
    pw_fetcher: PlaywrightFetcher | None,
    extractor: OpportunityExtractor,
    repo: CrawlerRepository,
    summary: CrawlRunSummary,
) -> None:
    if is_instagram_url(cand.canonical_url):
        if pw_fetcher is not None:
            doc = pw_fetcher.fetch(
                cand.canonical_url,
                platform="instagram",
                require_cookie=True,
                wait_selector="article",
            )
            if not doc.ok or len(doc.text.strip()) < 40:
                detail = doc.blocked_reason or doc.error or "caption_kosong"
                _save_instagram_pending_draft(
                    cand=cand,
                    repo=repo,
                    summary=summary,
                    reason=(
                        "Cookie IG belum tersedia/expired — gunakan Quick-Paste untuk "
                        f"lengkapi caption ({detail})."
                    ),
                )
                return
        else:
            _save_instagram_pending_draft(
                cand=cand,
                repo=repo,
                summary=summary,
                reason="Cookie IG belum tersedia/expired — gunakan Quick-Paste untuk lengkapi caption.",
            )
            return
    else:
        doc = fetcher.fetch(cand.canonical_url)
        if not doc.ok:
            reason = doc.blocked_reason or doc.error or "empty_content"
            summary.fetch_failed += 1
            summary.failed_items.append(
                CrawlFailureItem(
                    source=cand.source_slug,
                    url=cand.canonical_url,
                    stage="fetch",
                    reason=reason,
                )
            )
            repo.upsert_seen_url(
                url_hash=cand.url_hash,
                canonical_url=cand.canonical_url,
                source_id=cand.source_id,
                target_type="competition",
                search_keyword=cand.discovered_keyword,
                decision="fetch_failed",
                rejection_reason=reason,
            )
            return

    comp = extractor.extract_competition(doc)
    gate = evaluate_competition_gate(comp, cand.canonical_url)

    if gate.competition_status == "rejected":
        summary.competitions_rejected += 1
        repo.upsert_seen_url(
            url_hash=cand.url_hash,
            canonical_url=cand.canonical_url,
            source_id=cand.source_id,
            target_type="competition",
            search_keyword=cand.discovered_keyword,
            decision=gate.seen_decision,
            rejection_reason=gate.reason,
        )
        return

    c_hash = hash_content(f"{comp.title}\n{comp.eligibility or ''}\n{comp.summary_content}")
    embedding = extractor.embed_text(
        f"{comp.title} {comp.organizer or ''} {' '.join(comp.tags)} {comp.summary_content}"
    )
    comp_id = repo.upsert_competition(
        source_id=cand.source_id,
        source_url=cand.canonical_url,
        content_hash=c_hash,
        discovered_keyword=cand.discovered_keyword,
        comp=comp,
        gate=gate,
        embedding=embedding,
    )
    repo.upsert_seen_url(
        url_hash=cand.url_hash,
        canonical_url=cand.canonical_url,
        source_id=cand.source_id,
        target_type="competition",
        search_keyword=cand.discovered_keyword,
        decision=gate.seen_decision,
        rejection_reason=gate.reason if gate.competition_status == "draft" else None,
    )

    if gate.competition_status == "published":
        summary.competitions_published += 1
        if gate.queue_wa_broadcast and settings.wa_group_id.strip():
            msg = render_wa_broadcast_message(
                title=comp.title,
                organizer=comp.organizer,
                eligibility=comp.eligibility,
                deadline_at=comp.deadline_at,
                registration_url=comp.registration_url,
                source_url=cand.canonical_url,
            )
            queued = repo.queue_whatsapp_broadcast(
                competition_id=comp_id,
                target_group_id=settings.wa_group_id.strip(),
                delivery_mode=settings.wa_delivery_mode,
                rendered_message=msg,
            )
            if queued:
                summary.wa_queued += 1
    else:
        summary.competitions_draft += 1


def _run_source(
    *,
    source: CrawlSourceConfig,
    pool: ConnectionPool,
    fetcher: HttpFetcher,
    pw_fetcher: PlaywrightFetcher,
    extractor: OpportunityExtractor,
    limit: int,
    keywords_override: list[str] | None,
    summary: CrawlRunSummary,
) -> None:
    adapter = build_adapter(source)
    if adapter is None:
        return

    logger.info("Menjalankan sumber {} ({}/{})", source.slug, source.target_type, source.adapter_type)
    try:
        candidates = adapter.discover(limit=limit, keywords_override=keywords_override)
    except Exception as exc:
        err = f"{source.slug}: discovery gagal: {exc}"
        logger.error(err)
        summary.errors.append(err)
        summary.failed_items.append(
            CrawlFailureItem(
                source=source.slug,
                url=source.base_url or source.slug,
                stage="discover",
                reason=str(exc),
            )
        )
        with transaction(pool) as conn:
            CrawlerRepository(conn).update_source_status(source.id, status="failed", error=str(exc))
        return

    summary.sources_processed += 1
    summary.discovered += len(candidates)
    had_item_error = False

    for cand in candidates:
        try:
            with transaction(pool) as conn:
                repo = CrawlerRepository(conn)
                if repo.is_url_seen_final(cand.url_hash):
                    summary.skipped_seen += 1
                    continue

                if source.target_type == "job":
                    _process_job_candidate(
                        cand=cand,
                        fetcher=fetcher,
                        extractor=extractor,
                        repo=repo,
                        summary=summary,
                    )
                else:
                    _process_competition_candidate(
                        cand=cand,
                        fetcher=fetcher,
                        pw_fetcher=pw_fetcher,
                        extractor=extractor,
                        repo=repo,
                        summary=summary,
                    )
        except Exception as exc:
            had_item_error = True
            err = f"{source.slug} ({cand.canonical_url}): {exc}"
            logger.exception("Gagal memproses kandidat {}", cand.canonical_url)
            summary.errors.append(err)
            summary.failed_items.append(
                CrawlFailureItem(
                    source=source.slug,
                    url=cand.canonical_url,
                    stage="extract",
                    reason=str(exc),
                )
            )

    with transaction(pool) as conn:
        CrawlerRepository(conn).update_source_status(
            source.id,
            status="partial_error" if had_item_error else "ok",
            error=summary.errors[-1] if had_item_error and summary.errors else None,
        )


def run_crawler(
    *,
    target_type: TargetType | None = None,
    source_slug: str | None = None,
    limit_per_source: int | None = None,
    keywords_override: list[str] | None = None,
    pool: ConnectionPool | None = None,
    fetcher: HttpFetcher | None = None,
    extractor: OpportunityExtractor | None = None,
) -> CrawlRunSummary:
    """Jalankan orkestrasi crawler untuk sumber aktif dengan PostgreSQL advisory lock."""
    summary = CrawlRunSummary()
    owns_pool = pool is None
    active_pool = pool or open_pool()
    owns_fetcher = fetcher is None
    active_fetcher = fetcher or HttpFetcher()
    active_pw_fetcher = PlaywrightFetcher()
    active_extractor = extractor or OpportunityExtractor()
    effective_limit = limit_per_source or settings.crawl_max_urls_per_source

    try:
        with active_pool.connection() as lock_conn:
            if not pg_try_advisory_lock(lock_conn, _CRAWLER_ADVISORY_LOCK_KEY):
                logger.warning("Crawler sudah berjalan di proses lain; dilewati.")
                summary.errors.append("crawler_lock_busy")
                return summary

            try:
                with transaction(active_pool) as conn:
                    sources = CrawlerRepository(conn).list_enabled_sources(
                        target_type=target_type,
                        source_slug=source_slug,
                    )

                for source in sources:
                    _run_source(
                        source=source,
                        pool=active_pool,
                        fetcher=active_fetcher,
                        pw_fetcher=active_pw_fetcher,
                        extractor=active_extractor,
                        limit=effective_limit,
                        keywords_override=keywords_override,
                        summary=summary,
                    )
            finally:
                lock_conn.execute("SELECT pg_advisory_unlock(%s)", (_CRAWLER_ADVISORY_LOCK_KEY,))
    finally:
        active_pw_fetcher.close()
        if owns_fetcher:
            active_fetcher.close()
        if owns_pool:
            active_pool.close()

    return summary


def extract_competition_from_input(
    raw_input: str,
    *,
    save_to_db: bool = True,
    pool: ConnectionPool | None = None,
    fetcher: HttpFetcher | None = None,
    extractor: OpportunityExtractor | None = None,
) -> dict[str, Any]:
    """Shared Quick-Paste extractor untuk dipanggil langsung oleh apps/api (/admin)."""
    cleaned_input = raw_input.strip()
    if not cleaned_input:
        raise ValueError("Input URL atau teks tidak boleh kosong.")

    active_extractor = extractor or OpportunityExtractor()
    if is_http_url(cleaned_input):
        canonical = canonicalize_url(cleaned_input)
        owns_fetcher = fetcher is None
        active_fetcher = fetcher or HttpFetcher()
        try:
            doc = active_fetcher.fetch(canonical)
        finally:
            if owns_fetcher:
                active_fetcher.close()
        if not doc.ok:
            raise RuntimeError(doc.blocked_reason or doc.error or "Gagal mengambil konten URL.")
        source_url = canonical
    else:
        text = clean_text(cleaned_input)
        c_hash = hash_content(text)
        source_url = f"manual://quick-paste/{c_hash[:16]}"
        doc = FetchedDocument(
            url=source_url,
            canonical_url=source_url,
            title=text.splitlines()[0][:120] if text else "Quick-Paste Lomba",
            text=text,
        )

    extraction: CompetitionExtraction = active_extractor.extract_competition(doc)
    # Quick-Paste selalu masuk sebagai draft agar ditinjau admin di Approval Gate.
    draft_gate = GateDecision(
        competition_status="draft",
        seen_decision="needs_review",
        reason="Input Quick-Paste admin menunggu tinjauan sebelum publikasi.",
        queue_wa_broadcast=False,
    )

    competition_id: str | None = None
    if save_to_db:
        owns_pool = pool is None
        active_pool = pool or open_pool()
        try:
            c_hash = hash_content(
                f"{extraction.title}\n{extraction.eligibility or ''}\n{extraction.summary_content}"
            )
            embedding = active_extractor.embed_text(
                f"{extraction.title} {extraction.organizer or ''} {extraction.summary_content}"
            )
            with transaction(active_pool) as conn:
                repo = CrawlerRepository(conn)
                competition_id = repo.upsert_competition(
                    source_id=None,
                    source_url=source_url,
                    content_hash=c_hash,
                    discovered_keyword="quick-paste",
                    comp=extraction,
                    gate=draft_gate,
                    embedding=embedding,
                )
                repo.upsert_seen_url(
                    url_hash=hash_url(source_url),
                    canonical_url=source_url,
                    source_id=None,
                    target_type="competition",
                    search_keyword="quick-paste",
                    decision="needs_review",
                    rejection_reason=draft_gate.reason,
                )
        finally:
            if owns_pool:
                active_pool.close()

    return {
        "id": competition_id,
        "source_url": source_url,
        "status": draft_gate.competition_status,
        "extraction": extraction.model_dump(mode="json"),
    }
