from fastapi.testclient import TestClient

from app.api import health
from app.main import app


def test_live_reports_service_and_mock_mode() -> None:
    with TestClient(app) as client:
        response = client.get("/api/health/live", headers={"X-Request-ID": "test-request"})

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "api", "execution_mode": "mock"}
    assert response.headers["X-Request-ID"] == "test-request"


def test_ready_returns_contract_error_when_database_is_unavailable(monkeypatch) -> None:
    async def unavailable() -> bool:
        return False

    monkeypatch.setattr(health, "database_is_ready", unavailable)
    with TestClient(app) as client:
        response = client.get("/api/health/ready", headers={"X-Request-ID": "ready-test"})

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "DATABASE_UNAVAILABLE",
            "message": "数据库当前不可用",
            "details": None,
            "request_id": "ready-test",
        }
    }
