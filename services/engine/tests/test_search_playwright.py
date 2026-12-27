from campusgrow_engine.crawler.search_playwright import validate_result
from campusgrow_engine.crawler.validation_info import check_legitimacy_deterministic


def test_search_result_validation_matches_deterministic_checker():
    title = "Backend role"
    snippet = "Transfer biaya admin untuk melamar"
    url = "https://jobs.example/apply"
    result = validate_result(title, snippet, url)
    expected = check_legitimacy_deterministic(f"{title}\n{snippet}\n{url}")

    assert result == {
        "decision": expected.decision,
        "confidence": expected.confidence,
        "risk_score": expected.risk_score,
        "reasons": expected.reasons,
    }
