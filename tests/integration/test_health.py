"""Testes de integração para os endpoints de saúde (/health/live e /health/ready)."""

from pathlib import Path

from fastapi.testclient import TestClient

from notify.config import Settings
from notify.main import create_app


def test_health_live_and_ready_return_ok(tmp_path: Path) -> None:
    """Garante que /health/live e /health/ready retornam HTTP 200 com banco acessível."""
    db_file = tmp_path / "health.db"
    app = create_app(Settings(database_url=f"sqlite:///{db_file}"))
    with TestClient(app) as client:
        live = client.get("/health/live")
        assert live.status_code == 200
        assert live.json() == {"status": "ok"}

        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json() == {"status": "ready"}
