from campusgrow_engine.crawler import runner
from campusgrow_engine.crawler.models import SourceSpec
from campusgrow_engine.crawler.validation_info import (
    assess_legitimacy_with_llm,
    check_legitimacy_deterministic,
)


def test_legitimate_job_is_valid():
    result = check_legitimacy_deterministic(
        "Backend engineer at Acme. Apply at https://acme.example/jobs."
    )
    assert result.decision == "valid"
    assert result.risk_score == 0
    assert result.confidence == 100


def test_fee_transfer_scam_is_rejected():
    result = check_legitimacy_deterministic("Lowongan kerja: transfer biaya admin untuk uang jaminan.")
    assert result.decision == "rejected"
    assert any("fee" in reason.lower() or "transfer" in reason.lower() for reason in result.reasons)


def test_wa_only_and_shortlink_are_rejected_below_confidence_threshold():
    result = check_legitimacy_deterministic("Hubungi WhatsApp 081234567890 di https://bit.ly/apply")
    assert result.decision == "rejected"
    assert result.risk_score == 60
    assert result.confidence == 40


def test_llm_disabled_falls_back(monkeypatch):
    monkeypatch.setattr("campusgrow_engine.crawler.validation_info.settings.llm_enabled", False)
    result = assess_legitimacy_with_llm("Role at Acme")
    assert result.decision == "valid"
    assert result.used_llm is False


def test_runner_summary_marks_dry_run(monkeypatch):
    monkeypatch.setattr(runner, "iter_jobs", lambda *args, **kwargs: iter(()))
    source = SourceSpec(slug="test", name="Test", adapter_type="rss", base_url="https://example.test")
    summary = runner.run_job_source(source, dry_run=True)
    assert summary.dry_run is True
