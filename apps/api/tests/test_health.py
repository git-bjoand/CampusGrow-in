from campusgrow_api.main import app, health


def test_health_endpoint_returns_ok() -> None:
    assert app.title == "CampusGrow-in API"
    assert health() == {"status": "ok", "service": "campusgrow-api"}
