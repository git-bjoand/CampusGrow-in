from campusgrow_engine.crawler.cleaner import clean_text, infer_region_tags
from campusgrow_engine.crawler.url_utils import (
    canonicalize_url,
    hash_content,
    hash_url,
    is_http_url,
)


def test_canonicalize_url_strips_tracking_and_normalizes() -> None:
    raw = "HTTPS://Example.COM:443/lomba/hackathon/?utm_source=ig&fbclid=abc&id=42#daftar"
    assert canonicalize_url(raw) == "https://example.com/lomba/hackathon?id=42"


def test_hash_url_and_content_are_deterministic() -> None:
    u1 = canonicalize_url("https://example.com/a/?utm_medium=social")
    u2 = canonicalize_url("https://example.com/a")
    assert hash_url(u1) == hash_url(u2)
    assert hash_content("Hello   world\n\n!") == hash_content("Hello world !")
    assert is_http_url(u1) is True
    assert is_http_url("manual://quick-paste/123") is False


def test_clean_text_and_infer_region_tags() -> None:
    assert clean_text("Halo\t\tdunia\n\n\n\noke") == "Halo dunia\n\noke"
    id_tags = infer_region_tags("Jakarta, Indonesia", "Magang hybrid data analyst", ["SQL"])
    assert "indonesia" in id_tags
    assert "sql" in id_tags

    global_tags = infer_region_tags("Worldwide", "Remote Python Engineer", ["Python"])
    assert "global" in global_tags
    assert "remote" in global_tags
