from fastapi.testclient import TestClient

from app.main import app


def test_metrics_endpoint_exposes_prometheus_metrics() -> None:
    client = TestClient(app)
    health_resp = client.get("/health")
    assert health_resp.status_code == 200

    metrics_resp = client.get("/metrics")
    assert metrics_resp.status_code == 200
    body = metrics_resp.text
    assert "shelfwatch_http_requests_total" in body
    assert "shelfwatch_http_request_duration_seconds" in body
    assert "shelfwatch_stock_movements_total" in body
    assert "shelfwatch_alerts_total" in body
