"""CORS coverage for separately hosted frontend deployments."""

from fastapi.testclient import TestClient

from memorymesh.api import create_app


def test_cors_preflight_normalizes_origins_and_allows_preview_regex(monkeypatch) -> None:
    origin = "https://memory-mesh-feature-alphas-projects-9b132795.vercel.app"
    monkeypatch.setenv("ALLOWED_ORIGINS", " https://memory-mesh-weld.vercel.app/ , https://other.example/ ")
    monkeypatch.setenv(
        "ALLOWED_ORIGIN_REGEX",
        r"https://memory-mesh-.*-alphas-projects-9b132795\.vercel\.app",
    )

    with TestClient(create_app()) as client:
        configured_origin = "https://memory-mesh-weld.vercel.app"
        configured = client.options(
            "/ask",
            headers={
                "Origin": configured_origin,
                "Access-Control-Request-Method": "GET",
            },
        )
        response = client.options(
            "/ask",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert configured.status_code == 200
    assert configured.headers["access-control-allow-origin"] == configured_origin
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "GET" in response.headers["access-control-allow-methods"]
