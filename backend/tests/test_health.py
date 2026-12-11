from fastapi.testclient import TestClient

from app.main import app


def test_health():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_prometheus():
    client = TestClient(app)
    metrics = client.get("/metrics", headers={"X-Responding-Web-Server": "web1"})
    assert metrics.status_code == 200

    response = client.get("/prometheus")
    assert response.status_code == 200
    body = response.text
    assert "http_requests_total" in body
    assert "http_request_duration_seconds" in body
    assert 'alchemy_metrics_served_total{responding_web_server="web1"}' in body


def test_unknown_urls_share_one_label():
    client = TestClient(app)
    client.get("/no-such-page-12345")

    body = client.get("/prometheus").text
    assert 'path="unmatched",status="404"' in body
    assert "no-such-page-12345" not in body


def test_crash_is_counted_as_500():
    def boom():
        raise RuntimeError("boom")

    app.add_api_route("/test-boom", boom)
    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/test-boom").status_code == 500

    body = client.get("/prometheus").text
    assert 'path="/test-boom",status="500"' in body

