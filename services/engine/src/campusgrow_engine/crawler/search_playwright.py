"""Search DuckDuckGo and validate result snippets."""

import argparse
import json
from urllib.parse import quote_plus

from playwright.sync_api import Error, sync_playwright

from campusgrow_engine.crawler.policy import canonicalize_url, unwrap_search_redirect
from campusgrow_engine.crawler.validation_info import check_legitimacy_deterministic


def validate_result(title: str, snippet: str, url: str) -> dict[str, object]:
    validation = check_legitimacy_deterministic(f"{title}\n{snippet}\n{url}")
    return {
        "decision": validation.decision,
        "confidence": validation.confidence,
        "risk_score": validation.risk_score,
        "reasons": validation.reasons,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keyword", required=True)
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--timeout", type=int, default=30000)
    parser.add_argument(
        "--engine", choices=("bing", "google", "duckduckgo"), default="bing"
    )
    args = parser.parse_args()
    if args.limit < 1 or args.timeout < 1:
        parser.error("--limit and --timeout must be positive")

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=not args.headed)
            try:
                page = browser.new_page()
                urls = {
                    "bing": f"https://www.bing.com/search?q={quote_plus(args.keyword)}",
                    "google": f"https://www.google.com/search?q={quote_plus(args.keyword)}",
                    "duckduckgo": f"https://duckduckgo.com/?q={quote_plus(args.keyword)}",
                }
                page.goto(
                    urls[args.engine],
                    timeout=args.timeout,
                    wait_until="domcontentloaded",
                )
                page.wait_for_timeout(1000)
                selectors = {
                    "bing": "li.b_algo",
                    "google": "div.MjjYud",
                    "duckduckgo": 'article[data-testid="result"], .result',
                }
                results = page.locator(selectors[args.engine])

                found = []
                seen = set()
                for item in results.all():
                    selector = "h2 a" if args.engine != "duckduckgo" else "a"
                    link = item.locator(selector).first
                    title = link.inner_text().strip()
                    raw_url = link.get_attribute("href") or ""
                    if not title or not raw_url:
                        continue
                    url = canonicalize_url(unwrap_search_redirect(raw_url))
                    if not url.startswith(("http://", "https://")) or url in seen:
                        continue
                    seen.add(url)
                    snippet_selector = {
                        "bing": ".b_caption p, p",
                        "google": "div.VwiC3b, span",
                        "duckduckgo": '[data-testid="result-snippet"], .result__snippet',
                    }[args.engine]
                    snippet = item.locator(snippet_selector).first
                    snippet_text = snippet.inner_text().strip() if snippet.count() else ""
                    found.append({
                        "title": title,
                        "url": url,
                        "snippet": snippet_text,
                        "validation": validate_result(title, snippet_text, url),
                    })
                    if len(found) >= args.limit:
                        break
            finally:
                browser.close()
    except Error as exc:
        error = str(exc)
        if "ERR_CERT_" in error or "ERR_NAME_NOT_RESOLVED" in error:
            parser.exit(
                1,
                f"Search engine connection failed: {error}. "
                "Try --engine bing or --engine google.\n",
            )
        if (
            "executable doesn't exist" in error.lower()
            or "browser has been closed" in error.lower()
        ):
            parser.exit(1, "Chromium unavailable. Install it with: playwright install chromium\n")
        raise

    print(json.dumps(found, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
