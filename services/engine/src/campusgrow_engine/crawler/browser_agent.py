"""Human-paced, bounded browser crawler for jobs and competitions."""

import json
import re
from collections.abc import Callable
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qsl, quote_plus, unquote, urlencode, urljoin, urlsplit, urlunsplit

import httpx
from loguru import logger
from openai import OpenAI
from playwright.sync_api import sync_playwright
from pydantic import BaseModel, Field
from pypdf import PdfReader

from campusgrow_engine.config import settings
from campusgrow_engine.crawler.competition_extractor import (
    evaluate_competition_gate,
    extract_competition_llm,
)
from campusgrow_engine.crawler.competition_fetcher import fetch_page_content
from campusgrow_engine.crawler.competition_models import CompetitionGateResult
from campusgrow_engine.crawler.cookies import DEFAULT_COOKIES_DIR, load_cookies, save_cookies
from campusgrow_engine.crawler.models import JobCandidate
from campusgrow_engine.crawler.policy import (
    canonicalize_url,
    compute_job_content_hash,
    default_valid_until,
    extract_skill_tags,
    google_drive_download_url,
    infer_kind,
    normalize_tags,
    parse_datetime,
    sha256_hex,
    unwrap_search_redirect,
)
from campusgrow_engine.crawler.repository import (
    enqueue_whatsapp_broadcast,
    get_active_seen_hashes,
    record_seen_url,
    should_skip_seen,
    upsert_competition,
    upsert_job,
)
from campusgrow_engine.db import transaction

MULTI_EVENT_HOSTS = frozenset(
    "luarkampus.id infolomba.id infolomba.net eventkampus.com informasilomba.com "
    "eventbrite.com devpost.com kaggle.com linktr.ee s.id instagram.com linkedin.com "
    "kalibrr.com dealls.com karirhub.kemnaker.go.id glints.com jobstreet.com "
    "id.jobstreet.com remotive.com remoteok.com weworkremotely.com wellfound.com "
    "techinasia.com loker.id".split()
)


class LocalSeenStore:
    def __init__(self, path: Path):
        self.path = path

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def active_seen_hashes(
        self,
        url_hashes: list[str],
        *,
        target_type: Literal["job", "competition"] | None = None,
        now: datetime | None = None,
    ) -> set[str]:
        data = self._read()
        return {
            key
            for key in url_hashes
            if isinstance(data.get(key), dict)
            and (target_type is None or data[key].get("target_type") == target_type)
            and should_skip_seen(
                data[key].get("decision"),
                _parse_seen_time(data[key].get("checked_at")),
                now=now,
            )
        }

    def record(
        self,
        url_hash: str,
        *,
        canonical_url: str,
        target_type: Literal["job", "competition"],
        decision: str,
        keyword: str | None = None,
    ) -> None:
        data = self._read()
        data[url_hash] = {
            "canonical_url": canonical_url,
            "target_type": target_type,
            "decision": decision,
            "checked_at": datetime.now(UTC).isoformat(),
            "keyword": keyword,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


def _parse_seen_time(value: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(value) if value else None
    except ValueError:
        return None


def capture_login_cookies(
    slug: str,
    login_url: str,
    *,
    profile_dir: Path | None = None,
    cookies_dir: Path = DEFAULT_COOKIES_DIR,
    wait_fn: Callable[[], None] | None = None,
) -> dict[str, object]:
    with PlaywrightBrowser(headed=True, block_media=False, profile_dir=profile_dir) as browser:
        browser.open_url(login_url)
        (
            wait_fn
            or (
                lambda: input(
                    "Login di jendela browser, lalu tekan Enter di terminal "
                    "untuk menyimpan cookies..."
                )
            )
        )()
        return save_cookies(slug, browser._context.cookies(), cookies_dir=cookies_dir)


class ObservedLink(BaseModel):
    index: int
    text: str
    href: str
    snippet: str = ""


def dedupe_serp_by_domain(links: list[ObservedLink]) -> tuple[list[ObservedLink], int]:
    chosen: dict[str, tuple[tuple[int, int], int, ObservedLink]] = {}
    multi = []
    for order, link in enumerate(links):
        parts = urlsplit(link.href)
        host = parts.netloc.lower().removeprefix("www.")
        if host in MULTI_EVENT_HOSTS:
            multi.append((order, link))
            continue
        rank = (len([p for p in parts.path.split("/") if p]), len(parts.path))
        if host not in chosen or rank < chosen[host][0]:
            chosen[host] = (rank, order, link)
    kept = [
        link for _, link in sorted([*multi, *((order, link) for _, order, link in chosen.values())])
    ]
    kept = [link.model_copy(update={"index": i}) for i, link in enumerate(kept, 1)]
    return kept, len(links) - len(kept)


class PageObservation(BaseModel):
    url: str
    canonical_url: str
    title: str = ""
    text: str = ""
    links: list[ObservedLink] = Field(default_factory=list)
    poster_url: str | None = None
    blocked_reason: str | None = None


DEFAULT_STRIP_SELECTORS = ["header", "nav", "footer", "aside", "script", "style", "noscript"]
SITE_EXTRACTION_PROFILES: dict[str, dict[str, list[str]]] = {
    "linkedin.com": {
        "detail_selectors": [
            ".jobs-search__job-details--wrapper",
            ".jobs-details__main-content",
            ".job-view-layout",
            "main",
        ],
        "listing_link_selectors": [
            "a[href*='/jobs/view/']",
            "a.job-card-container__link",
            "a.job-card-list__title--link",
        ],
        "strip_selectors": [
            "header",
            "nav",
            "footer",
            ".jobs-similar-jobs",
            ".jobs-premium-upsell",
            "[data-test-id='similar-jobs']",
            ".artdeco-global-alert",
        ],
    },
    "jobstreet.com": {
        "detail_selectors": [
            "[data-automation='jobDetailsPage']",
            "[data-automation='jobAdDetails']",
            "main",
        ],
        "listing_link_selectors": [
            "a[data-automation='jobTitle']",
            "a[href*='/id/job/']",
            "a[href*='/job/']",
        ],
        "strip_selectors": [
            "header",
            "nav",
            "footer",
            "[data-automation='recommendedJobs']",
            "[data-automation='job-detail-report']",
        ],
    },
    "wellfound.com": {
        "detail_selectors": ["[data-test='JobDetail']", "main", "article"],
        "listing_link_selectors": ["a[href*='/jobs/']"],
        "strip_selectors": ["header", "nav", "footer"],
    },
    "glints.com": {
        "detail_selectors": ["[class*='JobDetail']", "main", "article"],
        "listing_link_selectors": ["a[href*='/opportunities/jobs/']"],
        "strip_selectors": ["header", "nav", "footer"],
    },
    "kitalulus.com": {
        "detail_selectors": ["main", "article"],
        "listing_link_selectors": ["a[href*='/lowongan/']"],
        "strip_selectors": ["header", "nav", "footer"],
    },
}


def get_site_profile(url: str) -> dict[str, list[str]]:
    host = (urlsplit(url).hostname or "").lower().removeprefix("www.")
    return next(
        (
            profile
            for suffix, profile in SITE_EXTRACTION_PROFILES.items()
            if host == suffix or host.endswith("." + suffix)
        ),
        {
            "detail_selectors": [],
            "listing_link_selectors": [],
            "strip_selectors": DEFAULT_STRIP_SELECTORS,
        },
    )


class AgentStepAction(BaseModel):
    action: Literal["open_link", "scroll", "done", "skip"]
    link_index: int | None = None
    reason: str = ""


class AgentSiteOutcome(BaseModel):
    target: Literal["job", "competition"]
    seed_url: str
    visited_urls: list[str]
    steps_taken: int
    decision: str
    status: Literal["saved", "draft", "rejected", "skipped_seen", "blocked", "failed"]
    reason: str | None = None
    job: JobCandidate | None = None
    competition_gate: CompetitionGateResult | None = None


class AgentRunSummary(BaseModel):
    target: Literal["job", "competition"]
    keyword: str | None = None
    engine: str
    candidates_found: int = 0
    saved: int = 0
    draft: int = 0
    rejected: int = 0
    skipped_seen: int = 0
    blocked: int = 0
    failed: int = 0
    status: Literal["ok", "partial_error", "failed"] = "ok"
    error: str | None = None
    sample_titles: list[str] = Field(default_factory=list)


def detect_block(url: str, title: str, text: str) -> str | None:
    haystack = f"{url} {title} {text[:2000]}".casefold()
    if any(
        word in haystack
        for word in (
            "/sorry/",
            "recaptcha",
            "just a moment",
            "attention required",
            "verify you are human",
        )
    ):
        return "captcha_or_challenge"
    if len(text.strip()) < 120 and any(
        word in haystack for word in ("sign in to view", "log in to continue")
    ):
        return "login_wall"
    return None


class PlaywrightBrowser:
    def __init__(
        self,
        *,
        headed: bool = False,
        block_media: bool = True,
        timeout_ms: int = 20000,
        profile_dir: Path | None = None,
        cookies_file: Path | None = None,
    ):
        self.headed = headed
        self.block_media = block_media and not headed
        self.timeout_ms = timeout_ms
        self.profile_dir = profile_dir
        self.cookies_file = cookies_file

    def __enter__(self):
        self._playwright = sync_playwright().start()
        if self.profile_dir is not None:
            self.profile_dir.mkdir(parents=True, exist_ok=True)
            self._browser = None
            self._context = self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(self.profile_dir),
                headless=not self.headed,
                locale="id-ID",
                timezone_id="Asia/Jakarta",
                viewport={"width": 1280, "height": 800},
            )
        else:
            self._browser = self._playwright.chromium.launch(headless=not self.headed)
            self._context = self._browser.new_context(
                locale="id-ID",
                timezone_id="Asia/Jakarta",
                viewport={"width": 1280, "height": 800},
            )
        if self.block_media:
            self._context.route(
                "**/*",
                lambda route: (
                    route.abort()
                    if route.request.resource_type in {"image", "media", "font"}
                    else route.continue_()
                ),
            )
        if self.cookies_file is not None and self.cookies_file.exists():
            cookies = load_cookies(self.cookies_file)
            if cookies:
                self._context.add_cookies(cookies)
                logger.info("Loaded {} cookies from {}", len(cookies), self.cookies_file.name)
        self._page = self._context.pages[0] if self._context.pages else self._context.new_page()
        self._page.set_default_timeout(self.timeout_ms)
        return self

    def __exit__(self, *_):
        self._context.close()
        if self._browser is not None:
            self._browser.close()
        self._playwright.stop()

    def _observe(
        self, requested_url: str, *, mode: Literal["detail", "listing"] = "detail"
    ) -> PageObservation:
        url = self._page.url
        title = self._page.title()
        profile = get_site_profile(url or requested_url)
        text = self._page.evaluate(
            """({selectors, strip}) => {
                const root = [...selectors, 'main', 'article', '[role="main"]']
                    .flatMap(s => [...document.querySelectorAll(s)])
                    .find(el => (el.innerText || '').trim().length >= 120) || document.body;
                const clone = root.cloneNode(true);
                if (strip.length) {
                    clone.querySelectorAll(strip.join(',')).forEach(el => el.remove());
                }
                return (clone.innerText || '').replace(/\\n{3,}/g, '\\n\\n').trim().slice(0, 10000);
            }""",
            {
                "selectors": profile["detail_selectors"],
                "strip": profile["strip_selectors"] or DEFAULT_STRIP_SELECTORS,
            },
        )
        link_selector = ",".join(profile["listing_link_selectors"]) if mode == "listing" else ""
        rows = self._page.locator(link_selector or "a[href]").evaluate_all(
            "els => els.filter(a => { const r=a.getBoundingClientRect(); "
            "return r.width && r.height && a.innerText.trim() }).slice(0,40)"
            ".map(a => ({href:a.href,text:a.innerText.trim(),"
            "snippet:(a.parentElement?.innerText||'').trim().slice(0,300)}))"
        )
        if mode == "listing" and not rows and link_selector:
            rows = self._page.locator("a[href]").evaluate_all(
                "els => els.filter(a => { const r=a.getBoundingClientRect(); "
                "return r.width && r.height && a.innerText.trim() }).slice(0,40)"
                ".map(a => ({href:a.href,text:a.innerText.trim(),"
                "snippet:(a.parentElement?.innerText||'').trim().slice(0,300)}))"
            )
        links = [
            ObservedLink(index=i, href=row["href"], text=row["text"], snippet=row["snippet"])
            for i, row in enumerate(rows, 1)
        ]
        poster = self._page.locator('meta[property="og:image"]').first
        poster = poster.get_attribute("content") if poster.count() else None
        if not poster:
            poster = self._page.locator('meta[name="twitter:image"]').first
            poster = poster.get_attribute("content") if poster.count() else None
        if not poster:
            poster = self._page.locator("img").evaluate_all(
                "els => els.filter(i => {"
                " const r=i.getBoundingClientRect();"
                " const s=(i.currentSrc||i.src||'').toLowerCase();"
                " const a=(i.alt||'').toLowerCase();"
                " const w=i.naturalWidth||i.width||r.width;"
                " const h=i.naturalHeight||i.height||r.height;"
                " return w>=240 && h>=150 && !s.startsWith('data:image')"
                " && !/\\.svg(?:[?#]|$)|logo|icon|avatar/.test(s+' '+a);"
                " }).sort((a,b)=>(b.naturalWidth||b.width)*(b.naturalHeight||b.height)-"
                "(a.naturalWidth||a.width)*(a.naturalHeight||a.height))[0]?.currentSrc || null"
            )
        poster_url = urljoin(url, poster) if poster else None
        if poster_url and "drive.google.com/drive-viewer/" in poster_url.lower():
            poster_url = None
        return PageObservation(
            url=url or requested_url,
            canonical_url=canonicalize_url(url or requested_url),
            title=title,
            text=text,
            links=links,
            poster_url=poster_url,
            blocked_reason=detect_block(url, title, text),
        )

    def observe_page(self) -> PageObservation:
        return self._observe(self._page.url)

    def open_url(self, url: str) -> PageObservation:
        def pdf_observation(fetch_url: str | None = None, *, title: str = "PDF Document"):
            response = httpx.get(
                fetch_url or url,
                timeout=self.timeout_ms / 1000,
                follow_redirects=True,
                headers={"User-Agent": settings.crawler_user_agent},
            )
            response.raise_for_status()
            if not response.content.startswith(b"%PDF"):
                return None
            text = "\n\n".join(
                page.extract_text() or ""
                for page in PdfReader(BytesIO(response.content)).pages[:50]
            )[:10000]
            return PageObservation(
                url=url,
                canonical_url=canonicalize_url(url),
                title=title,
                text=text,
            )

        gdrive_url = google_drive_download_url(url)
        if gdrive_url:
            try:
                pdf = pdf_observation(gdrive_url, title="Google Drive PDF")
                if pdf:
                    return pdf
            except Exception:
                pass
        if urlsplit(url).path.lower().endswith(".pdf"):
            return pdf_observation() or PageObservation(
                url=url, canonical_url=canonicalize_url(url), title="PDF Document"
            )
        try:
            response = self._page.goto(url, wait_until="domcontentloaded")
        except Exception as exc:
            if "ERR_HTTP2" in str(exc).upper():
                page = fetch_page_content(url, timeout=self.timeout_ms / 1000)
                return PageObservation(
                    url=page.url,
                    canonical_url=page.canonical_url,
                    text=page.text,
                    links=[
                        ObservedLink(index=i, href=href, text=text)
                        for i, (href, text) in enumerate(page.links[:40], 1)
                    ],
                    poster_url=page.poster_url,
                )
            if "DOWNLOAD IS STARTING" in str(exc).upper():
                return pdf_observation() or PageObservation(
                    url=url, canonical_url=canonicalize_url(url), title="PDF Document"
                )
            raise
        content_type = (response.headers.get("content-type", "") if response else "").lower()
        if "application/pdf" in content_type or "octet-stream" in content_type:
            pdf = pdf_observation()
            if pdf:
                return pdf
        self._page.wait_for_timeout(1200)
        return self._observe(url)

    def scroll_down(self, *, mode: Literal["detail", "listing"] = "detail") -> PageObservation:
        self._page.evaluate("window.scrollBy(0, 900)")
        self._page.wait_for_timeout(800)
        return self._observe(self._page.url, mode=mode)

    def search_web(
        self,
        keyword: str,
        *,
        engine: Literal["duckduckgo", "bing", "google"] = "bing",
        max_results: int = 15,
        freshness: Literal["any", "day", "week", "month"] = "any",
        max_pages: int = 1,
    ) -> tuple[list[ObservedLink], str | None]:
        homes = {
            "duckduckgo": ("https://duckduckgo.com/", 'input[name="q"]'),
            "bing": (
                "https://www.bing.com/?cc=ID&setlang=id",
                '#sb_form_q, textarea[name="q"], input[name="q"]',
            ),
            "google": (
                "https://www.google.com/?hl=id&gl=ID",
                'textarea[name="q"], input[name="q"]',
            ),
        }
        urls = {
            "duckduckgo": f"https://duckduckgo.com/?q={quote_plus(keyword)}&ia=web",
            "bing": f"https://www.bing.com/search?q={quote_plus(keyword)}&cc=ID&setlang=id",
            "google": f"https://www.google.com/search?q={quote_plus(keyword)}&hl=id&gl=ID",
        }
        home, input_selector = homes[engine]
        try:
            self._page.goto(home, wait_until="domcontentloaded")
            search_input = self._page.locator(input_selector).first
            search_input.wait_for(state="visible", timeout=4000)
            search_input.click()
            search_input.fill("")
            search_input.press_sequentially(keyword, delay=45)
            self._page.wait_for_timeout(300)
            search_input.press("Enter")
        except Exception:
            self._page.goto(urls[engine], wait_until="domcontentloaded")
        selectors = {
            "bing": "li.b_algo h2 a",
            "google": "div#search a:has(h3), div.g a[href]:has(h3)",
            "duckduckgo": (
                'article[data-testid="result"] a[data-testid="result-title-a"], .result a.result__a'
            ),
        }
        try:
            self._page.wait_for_selector(selectors[engine], timeout=6000)
        except Exception:
            pass
        self._page.wait_for_timeout(1200)
        if freshness != "any":
            parts = urlsplit(self._page.url)
            param, value = {
                "bing": ("filters", f'ex1:"ez{"day week month".split().index(freshness) + 1}"'),
                "google": ("tbs", f"qdr:{ {'day': 'd', 'week': 'w', 'month': 'm'}[freshness] }"),
                "duckduckgo": ("df", {"day": "d", "week": "w", "month": "m"}[freshness]),
            }[engine]
            query = [(key, val) for key, val in parse_qsl(parts.query) if key != param]
            query.append((param, value))
            filtered_url = urlunsplit(parts._replace(query=urlencode(query)))
            self._page.goto(filtered_url, wait_until="domcontentloaded")
            try:
                self._page.wait_for_selector(selectors[engine], timeout=6000)
            except Exception:
                pass
            self._page.wait_for_timeout(1000)
        page = self._observe(self._page.url)
        if page.blocked_reason:
            return [], page.blocked_reason
        internal = ("duckduckgo.com", "bing.com", "google.com", "microsoft.com/privacy")
        result, seen = [], set()
        next_selectors = {
            "bing": "a.sb_pagN",
            "google": "a#pnnext",
            "duckduckgo": "button#more-results, a.result--more__btn",
        }
        page_limit = max(1, min(max_pages, 5))
        for page_num in range(1, page_limit + 1):
            rows = self._page.locator(selectors[engine]).evaluate_all(
                "els => els.map(a => ({href:a.href,text:a.innerText.trim(),"
                "snippet:(a.closest('li.b_algo, article[data-testid=result], .result, div.g')?."
                "querySelector('.b_caption p, p')?.innerText||'').trim().slice(0,300)}))"
            )
            for row in rows:
                href = row["href"]
                href = unwrap_search_redirect(href)
                if urlsplit(href).scheme not in {"http", "https"} or any(
                    domain in urlsplit(href).netloc.lower() for domain in internal
                ):
                    continue
                canonical = canonicalize_url(href)
                if canonical in seen:
                    continue
                seen.add(canonical)
                result.append(
                    ObservedLink(
                        index=len(result) + 1,
                        text=row["text"],
                        href=unquote(href),
                        snippet=row["snippet"],
                    )
                )
                if len(result) >= max_results:
                    break
            if len(result) >= max_results or page_num == page_limit:
                break
            next_page = self._page.locator(next_selectors[engine])
            try:
                if next_page.count() == 0 or not next_page.first.is_visible():
                    break
                next_page.first.click()
                self._page.wait_for_load_state("domcontentloaded")
                self._page.wait_for_selector(selectors[engine], timeout=6000)
                self._page.wait_for_timeout(1000)
            except Exception:
                break
        return result, None


def _client(client):
    if client is not None:
        return client
    if not settings.llm_base_url:
        raise RuntimeError("LLM_BASE_URL is not configured")
    return OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key or "not-needed")


def _json_call(prompt: str, *, llm_client=None, model=None) -> dict:
    kwargs = {
        "model": model or settings.llm_model,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": prompt}],
    }
    if not kwargs["model"]:
        raise RuntimeError("LLM_MODEL is not configured")
    client = _client(llm_client)
    try:
        response = client.chat.completions.create(**kwargs)
    except Exception as exc:
        if (
            "response_format" not in str(exc).lower()
            and "json_object" not in str(exc).lower()
            and getattr(exc, "status_code", None) != 400
        ):
            raise
        kwargs.pop("response_format")
        response = client.chat.completions.create(**kwargs)
    raw = re.sub(
        r"^\s*```(?:json)?\s*|\s*```\s*$",
        "",
        response.choices[0].message.content or "{}",
        flags=re.I,
    )
    return json.loads(raw)


def select_search_candidates_llm(
    keyword: str,
    target: Literal["job", "competition"],
    links: list[ObservedLink],
    *,
    limit: int,
    llm_client=None,
    model=None,
) -> list[ObservedLink]:
    if not links or limit <= 0:
        return []
    prompt = (
        f"Select relevant public {target} links for keyword {keyword!r}. "
        "Skip gambling, togel, spam, and unrelated domains. Select up to "
        f'{limit} most relevant links. Return JSON {{"selected_ids":[...]}}. IDs only from list.\n'
        + "\n".join(f"{x.index}: {x.text} | {x.href} | {x.snippet}" for x in links)
    )
    try:
        ids = _json_call(prompt, llm_client=llm_client, model=model).get("selected_ids")
        if not isinstance(ids, list):
            return links[:limit]
        selected = {int(i) for i in ids if str(i).isdigit()}
        return [link for link in links if link.index in selected][:limit]
    except (ValueError, TypeError, AttributeError, KeyError):
        return links[:limit]


def decide_next_browser_action_llm(
    target,
    accumulated_text,
    current_page,
    visited_urls,
    step,
    max_steps,
    *,
    llm_client=None,
    model=None,
) -> AgentStepAction:
    prompt = (
        f"Research {target} opportunity as human. Competition needs title, organizer, "
        "eligibility with verbatim quote, deadline, registration or guidebook; follow "
        "Guidebook/PDF/Syarat/FAQ/Daftar links or scroll if cut off. Job needs title, "
        "company, location, work_mode, requirements/description, application_url; follow "
        "detail/apply links or scroll. done once enough; skip unrelated/blog/login-only. "
        "Return JSON action open_link|scroll|done|skip, optional link_index, reason. "
        f"Step {step}/{max_steps}. Visited {visited_urls}. "
        f"Current {current_page.model_dump_json()}. Accumulated: {accumulated_text[-14000:]}"
    )
    return AgentStepAction.model_validate(_json_call(prompt, llm_client=llm_client, model=model))


def extract_job_llm(
    text: str, *, source_url: str, llm_client=None, model=None
) -> tuple[bool, JobCandidate | None, str | None]:
    prompt = (
        "Extract job JSON: is_job,title,company,location,work_mode,kind,tags,"
        "application_url,posted_at,valid_until,description. Set description as clean structured "
        "summary of responsibilities, qualifications/requirements, benefits/salary if stated, "
        "up to about 2500 chars; exclude navigation, footer, sidebar noise. Do not invent facts. "
        'Set "is_job": false if posting explicitly says "Closed to offers", '
        '"No longer accepting applications", or "Lowongan sudah ditutup". '
        f"Source {source_url}. Text:\n{text[:25000]}"
    )
    try:
        data = _json_call(prompt, llm_client=llm_client, model=model)
        if not data.get("is_job"):
            return False, None, "not a job"
        title, company = (
            str(data.get("title") or "").strip(),
            str(data.get("company") or "").strip(),
        )
        if not title or not company:
            return False, None, "missing title or company"
        location = data.get("location")
        if isinstance(location, list):
            location = (
                ", ".join(
                    item.strip() for item in location if isinstance(item, str) and item.strip()
                )[:160]
                or None
            )
        tags = normalize_tags(data.get("tags") or [])
        posted = parse_datetime(data.get("posted_at"))
        kind = infer_kind(title, tags, data.get("kind"))
        raw_mode = str(data.get("work_mode") or "").strip().lower()
        mode = {
            "onsite": "onsite",
            "on-site": "onsite",
            "di kantor": "onsite",
            "remote": "remote",
            "wfh": "remote",
            "work from home": "remote",
            "hybrid": "hybrid",
        }.get(raw_mode)
        source = canonicalize_url(source_url)
        application = canonicalize_url(data.get("application_url") or source)
        content = str(data.get("description") or "").strip()
        if len(content) < 40:
            content = re.sub(r"\s+", " ", text).strip()
        tags = extract_skill_tags(title, content, tags)
        job = JobCandidate(
            platform_origin=urlsplit(source).netloc,
            kind=kind,
            source_url=source,
            application_url=application,
            title=title,
            company=company,
            location=location,
            work_mode=mode,
            tags=tags,
            content=content[:10000],
            posted_at=posted,
            valid_until=parse_datetime(data.get("valid_until")) or default_valid_until(posted),
        )
        job.content_hash = compute_job_content_hash(
            job.title, job.company, job.content, job.location
        )
        return True, job, None
    except Exception as exc:
        return False, None, f"{type(exc).__name__}: {exc}"


def investigate_url_with_agent(
    url: str,
    *,
    target: Literal["job", "competition"],
    browser,
    discovered_keyword=None,
    source_id: int | None = None,
    max_steps=4,
    pool=None,
    dry_run=False,
    llm_client=None,
    on_outcome: Callable[[AgentSiteOutcome], None] | None = None,
    force_refresh: bool = False,
    seen_store: LocalSeenStore | None = None,
) -> AgentSiteOutcome:
    if max_steps < 1:
        raise ValueError("max_steps must be positive")
    canonical = canonicalize_url(url)
    if not force_refresh:
        active_seen = set()
        if not dry_run and pool is not None:
            with transaction(pool) as conn:
                active_seen = get_active_seen_hashes(
                    conn, [sha256_hex(canonical)], target_type=target
                )
        elif seen_store:
            active_seen = seen_store.active_seen_hashes([sha256_hex(canonical)], target_type=target)
        if active_seen:
            out = AgentSiteOutcome(
                target=target,
                seed_url=url,
                visited_urls=[],
                steps_taken=0,
                decision="already_seen",
                status="skipped_seen",
            )
            if on_outcome:
                on_outcome(out)
            logger.info(
                "[agent:{}] RESULT status={} decision={} url={} title=- reason=-",
                target,
                out.status,
                out.decision,
                url,
            )
            return out
    visited, chunks, observed_links, current = [], [], [], None
    for step in range(1, max_steps + 1):
        if current is None:
            current = browser.open_url(url)
        if current.canonical_url not in visited:
            visited.append(current.canonical_url)
        if current.blocked_reason:
            outcome = AgentSiteOutcome(
                target=target,
                seed_url=url,
                visited_urls=visited,
                steps_taken=step,
                decision="blocked",
                status="blocked",
                reason=current.blocked_reason,
            )
            if on_outcome:
                on_outcome(outcome)
            logger.info(
                "[agent:{}] RESULT status={} decision={} url={} title=- reason={}",
                target,
                outcome.status,
                outcome.decision,
                url,
                outcome.reason or "-",
            )
            return outcome
        chunks.append(current.text)
        observed_links.extend((link.href, link.text) for link in current.links)
        logger.info(
            "[agent:{}] STEP {}/{} url={} chars={}",
            target,
            step,
            max_steps,
            current.url,
            len(current.text),
        )
        action = decide_next_browser_action_llm(
            target, "\n\n".join(chunks), current, visited, step, max_steps, llm_client=llm_client
        )
        logger.info(
            "[agent:{}] STEP {}/{} action={} reason={}",
            target,
            step,
            max_steps,
            action.action,
            action.reason,
        )
        if action.action == "skip":
            outcome = AgentSiteOutcome(
                target=target,
                seed_url=url,
                visited_urls=visited,
                steps_taken=step,
                decision="rejected_not_opportunity",
                status="rejected",
                reason=action.reason,
            )
            if on_outcome:
                on_outcome(outcome)
            logger.info(
                "[agent:{}] RESULT status={} decision={} url={} title=- reason={}",
                target,
                outcome.status,
                outcome.decision,
                url,
                outcome.reason or "-",
            )
            return outcome
        if action.action == "done" or step == max_steps:
            break
        if action.action == "scroll":
            current = browser.scroll_down()
        elif action.action == "open_link":
            link = next((item for item in current.links if item.index == action.link_index), None)
            current = browser.open_url(link.href) if link else None
            if current is None:
                break
    text = "\n\n".join(chunks)
    if target == "job" and any(
        marker in text.casefold()
        for marker in (
            "closed to offers",
            "no longer accepting applications",
            "lowongan sudah ditutup",
            "this job is no longer available",
        )
    ):
        outcome = AgentSiteOutcome(
            target=target,
            seed_url=url,
            visited_urls=visited,
            steps_taken=min(step, max_steps),
            decision="rejected_expired",
            status="rejected",
            reason="job listing is closed",
        )
        if on_outcome:
            on_outcome(outcome)
        return outcome
    gate = None
    job = None
    if target == "job":
        detail_url = next(
            (
                visited_url
                for visited_url in reversed(visited)
                if re.search(
                    r"/jobs/view/|currentJobId=|/id/job/|/job/|/jobs/\d+", visited_url, re.I
                )
            ),
            canonical,
        )
        valid, job, reason = extract_job_llm(text, source_url=detail_url, llm_client=llm_client)
        status, decision = (
            ("saved", "accepted") if valid else ("rejected", "rejected_not_opportunity")
        )
    else:
        extraction = extract_competition_llm(
            text,
            source_url=canonical,
            discovered_keyword=discovered_keyword,
            llm_client=llm_client,
            observed_links=observed_links,
        )
        gate = evaluate_competition_gate(
            extraction,
            source_url=canonical,
            raw_text=text,
            discovered_keyword=discovered_keyword,
            poster_url=current.poster_url if current else None,
            followup_urls=visited[1:],
        )
        decision = gate.decision
        status = (
            "saved"
            if gate.competition_status == "published"
            else "draft"
            if gate.competition_status == "draft"
            else "rejected"
        )
        reason = gate.rejection_reason
    outcome = AgentSiteOutcome(
        target=target,
        seed_url=url,
        visited_urls=visited,
        steps_taken=min(step, max_steps),
        decision=decision,
        status=status,
        reason=reason,
        job=job,
        competition_gate=gate,
    )
    if not dry_run:
        if pool is None:
            raise RuntimeError("No database pool provided for non-dry-run")
        with transaction(pool) as conn:
            if job:
                upsert_job(conn, source_id=source_id, job=job)
            if gate and gate.should_save_competition and gate.candidate:
                competition_id, _ = upsert_competition(
                    conn,
                    source_id=source_id,
                    candidate=gate.candidate,
                    status=gate.competition_status or "draft",
                )
                if gate.should_queue_wa and settings.wa_group_id:
                    enqueue_whatsapp_broadcast(
                        conn,
                        competition_id=competition_id,
                        target_group_id=settings.wa_group_id,
                        delivery_mode=settings.wa_delivery_mode,
                        rendered_message=gate.rendered_wa_message or "",
                    )
            record_seen_url(
                conn,
                url_hash=sha256_hex(canonical),
                canonical_url=canonical,
                source_id=source_id,
                decision=decision,
                rejection_reason=reason,
                target_type=target,
                search_keyword=discovered_keyword,
            )
    if on_outcome:
        on_outcome(outcome)
    title = job.title if job else gate.candidate.title if gate and gate.candidate else "-"
    logger.info(
        "[agent:{}] RESULT status={} decision={} url={} title={} reason={}",
        target,
        status,
        decision,
        url,
        title or "-",
        reason or "-",
    )
    return outcome


def run_browser_agent(
    *,
    target: Literal["job", "competition"],
    keyword: str | None = None,
    url: str | None = None,
    listing_url: str | None = None,
    engine: Literal["duckduckgo", "bing", "google"] = "bing",
    limit: int = 3,
    max_steps: int = 4,
    headed: bool = False,
    profile_dir: Path | None = None,
    cookies_file: Path | None = None,
    source_id: int | None = None,
    pool=None,
    dry_run=False,
    browser=None,
    llm_client=None,
    on_outcome=None,
    freshness: Literal["any", "day", "week", "month"] = "any",
    max_pages: int = 2,
    force_refresh: bool = False,
    seen_cache_path: Path | None = None,
) -> AgentRunSummary:
    if sum(bool(value) for value in (keyword, url, listing_url)) != 1:
        raise ValueError("Provide exactly one of keyword, url, or listing_url")
    summary = AgentRunSummary(target=target, keyword=keyword, engine=engine)
    manager = (
        None
        if browser is not None
        else PlaywrightBrowser(headed=headed, profile_dir=profile_dir, cookies_file=cookies_file)
    )
    active = browser
    seen_store = LocalSeenStore(seen_cache_path) if seen_cache_path is not None else None
    try:
        if manager:
            active = manager.__enter__()
        if listing_url:
            page = active.open_url(listing_url)
            if isinstance(active, PlaywrightBrowser):
                page = active._observe(listing_url, mode="listing")
            if page.blocked_reason:
                summary.blocked += 1
                summary.status = "failed"
                summary.error = f"needs_reauth: {page.blocked_reason}"
                if on_outcome:
                    on_outcome(
                        AgentSiteOutcome(
                            target=target,
                            seed_url=listing_url,
                            visited_urls=[page.canonical_url],
                            steps_taken=1,
                            decision=page.blocked_reason,
                            status="blocked",
                            reason=page.blocked_reason,
                        )
                    )
                return summary
            listing_canonical = canonicalize_url(listing_url)
            found: dict[str, ObservedLink] = {}
            observations = [page]
            for _ in range(max(0, min(max_pages, 5) - 1)):
                observations.append(
                    active.scroll_down(mode="listing")
                    if isinstance(active, PlaywrightBrowser)
                    else active.scroll_down()
                )
            utility = re.compile(
                r"(?:login|signin|signup|register|privacy|terms|policy|help|about|logout)", re.I
            )
            for observation in observations:
                for link in observation.links:
                    canonical = canonicalize_url(link.href)
                    if (
                        urlsplit(link.href).scheme.lower() not in {"http", "https"}
                        or canonical == listing_canonical
                        or utility.search(urlsplit(link.href).path)
                    ):
                        continue
                    found.setdefault(canonical, link)
            links = list(found.values())
            hashes = [sha256_hex(canonicalize_url(link.href)) for link in links]
            active_hashes = set()
            if not force_refresh and links:
                if not dry_run and pool is not None:
                    with transaction(pool) as conn:
                        active_hashes = get_active_seen_hashes(conn, hashes, target_type=target)
                elif seen_store:
                    active_hashes = seen_store.active_seen_hashes(hashes, target_type=target)
            unseen = [
                link for link, key in zip(links, hashes, strict=True) if key not in active_hashes
            ]
            summary.skipped_seen += len(links) - len(unseen)
            unseen = [link.model_copy(update={"index": i}) for i, link in enumerate(unseen, 1)]
            detail_pattern = re.compile(r"/jobs/view/|currentJobId=|/id/job/|/job/|/jobs/\d+", re.I)
            detail_links = [link for link in unseen if detail_pattern.search(link.href)]
            if detail_links:
                unseen = detail_links + [
                    link
                    for link in unseen
                    if link not in detail_links
                    and not re.search(
                        r"/(?:jobs/?|id/jobs|jobs/collections|jobs/search-results)(?:[?#]|$)",
                        link.href,
                        re.I,
                    )
                ]
            unseen = [link.model_copy(update={"index": i}) for i, link in enumerate(unseen, 1)]
            candidates = select_search_candidates_llm(
                f"listing cards from {urlsplit(listing_url).netloc}",
                target,
                unseen,
                limit=limit,
                llm_client=llm_client,
            )
            logger.info(
                "LISTING url={} found={} skipped_seen={} selected={}",
                listing_url,
                len(links),
                summary.skipped_seen,
                len(candidates),
            )
        elif keyword:
            links, search_blocked = active.search_web(
                keyword,
                engine=engine,
                max_results=max(15, limit * 5),
                freshness=freshness,
                max_pages=max_pages,
            )
            unseen = links
            if not force_refresh and links:
                hashes = [sha256_hex(canonicalize_url(link.href)) for link in links]
                if not dry_run and pool is not None:
                    with transaction(pool) as conn:
                        active_hashes = get_active_seen_hashes(conn, hashes, target_type=target)
                else:
                    active_hashes = (
                        seen_store.active_seen_hashes(hashes, target_type=target)
                        if seen_store
                        else set()
                    )
                unseen = [
                    link
                    for link, url_hash in zip(links, hashes, strict=True)
                    if url_hash not in active_hashes
                ]
                summary.skipped_seen += len(links) - len(unseen)
            unseen, domain_deduped = dedupe_serp_by_domain(unseen)
            candidates = select_search_candidates_llm(
                keyword, target, unseen, limit=limit, llm_client=llm_client
            )
            logger.info(
                "[agent:{}] SEARCH engine={} keyword={} freshness={} found={} "
                "skipped_seen={} domain_deduped={} selected={}",
                target,
                engine,
                keyword,
                freshness,
                len(links),
                summary.skipped_seen,
                domain_deduped,
                len(candidates),
            )
            if not candidates and unseen:
                raw_summary = [
                    f"{link.index}:{link.text[:80]} ({urlsplit(link.href).netloc})"
                    for link in unseen[:5]
                ]
                logger.info("[agent:{}] RAW SERP {}", target, " | ".join(raw_summary))
            for candidate in candidates:
                logger.info("[agent:{}] CANDIDATE url={}", target, candidate.href)
        else:
            candidates = [ObservedLink(index=1, text=url, href=url)]
        summary.candidates_found = len(candidates)
        for candidate in candidates:
            try:
                outcome = investigate_url_with_agent(
                    candidate.href,
                    target=target,
                    browser=active,
                    discovered_keyword=keyword
                    or (
                        f"listing cards from {urlsplit(listing_url).netloc}"
                        if listing_url
                        else None
                    ),
                    source_id=source_id,
                    max_steps=max_steps,
                    pool=pool,
                    dry_run=dry_run,
                    llm_client=llm_client,
                    on_outcome=on_outcome,
                    force_refresh=force_refresh,
                    seen_store=seen_store,
                )
                if seen_store is not None and outcome.status != "skipped_seen":
                    seen_store.record(
                        sha256_hex(canonicalize_url(candidate.href)),
                        canonical_url=canonicalize_url(candidate.href),
                        target_type=target,
                        decision=outcome.decision or outcome.status,
                        keyword=keyword,
                    )
                setattr(summary, outcome.status, getattr(summary, outcome.status) + 1)
                title = (
                    outcome.job.title
                    if outcome.job
                    else outcome.competition_gate.candidate.title
                    if outcome.competition_gate and outcome.competition_gate.candidate
                    else None
                )
                if title and len(summary.sample_titles) < 5:
                    summary.sample_titles.append(title)
            except Exception as exc:
                summary.failed += 1
                summary.status = "partial_error"
                logger.warning("[agent:{}] candidate failed {}", target, type(exc).__name__)
                failed = AgentSiteOutcome(
                    target=target,
                    seed_url=candidate.href,
                    visited_urls=[],
                    steps_taken=0,
                    decision="failed",
                    status="failed",
                    reason=f"{type(exc).__name__}: {exc}",
                )
                if on_outcome:
                    on_outcome(failed)
    except Exception as exc:
        summary.status, summary.error = "failed", f"{type(exc).__name__}: {exc}"
    finally:
        if manager:
            manager.__exit__(None, None, None)
    if (
        summary.failed
        and summary.saved
        + summary.draft
        + summary.rejected
        + summary.skipped_seen
        + summary.blocked
    ):
        summary.status = "partial_error"
    return summary
