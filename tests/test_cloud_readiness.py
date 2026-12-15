"""Cloud Deployment Readiness Unit & Integration Tests (Render + Neon PostgreSQL).

Executes 5 fast, local-safe tests verifying Cloud PostgreSQL DSN normalization,
Render Blueprint secret hygiene, HTTPS reverse-proxy QR URLs, Gemini Live
rate-limit graceful fallback, and /health DB connectivity probing.

Usage:
    py -m pytest -v tests/test_cloud_readiness.py
    py -m pytest -v
"""

from __future__ import annotations

import re
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from src.copilot import traceability_copilot as copilot_mod
from src.db import PROJECT_ROOT, build_connection_kwargs
from src.integration.mock_national_api import app as mock_app, state as mock_state
from src.integration.schemas import PUBLIC_FORBIDDEN_FIELDS

MOCK_BASE_URL = "http://mockserver"
RENDER_YAML_PATH = PROJECT_ROOT / "render.yaml"


class TestGroup7CloudReadiness:
    """Group 7 — Cloud Deployment Guardrails (Render Web Service + Neon PostgreSQL)."""

    def test_tc_cld_01_database_url_normalization_and_ssl(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # 1. Cloud postgres:// URI automatically normalizes to postgresql:// + sslmode=require
        monkeypatch.setenv(
            "DATABASE_URL",
            "postgres://neondb_owner:secret_local_test@ep-cool-sea-12345.ap-southeast-1.aws.neon.tech/neondb",
        )
        monkeypatch.setenv("POSTGRES_SSLMODE", "")

        cfg = build_connection_kwargs()
        assert "dsn" in cfg
        assert cfg["dsn"].startswith("postgresql://")
        assert "sslmode=require" in cfg["dsn"]
        assert cfg["connect_timeout"] == 15

        # 2. Existing sslmode query param in DATABASE_URL is preserved without duplication
        monkeypatch.setenv(
            "DATABASE_URL",
            "postgresql://user:pw@db.example.com/app?sslmode=verify-full",
        )
        cfg_existing = build_connection_kwargs()
        assert cfg_existing["dsn"].count("sslmode=") == 1
        assert "sslmode=verify-full" in cfg_existing["dsn"]

        # 3. Empty DATABASE_URL falls back cleanly to local POSTGRES_* variables
        monkeypatch.setenv("DATABASE_URL", "")
        monkeypatch.setenv("POSTGRES_HOST", "localhost")
        monkeypatch.setenv("POSTGRES_PORT", "5432")
        monkeypatch.setenv("POSTGRES_DB", "sap_traceability_bridge")
        monkeypatch.setenv("POSTGRES_USER", "sap_bridge_user")
        monkeypatch.setenv("POSTGRES_PASSWORD", "local_test_pw")
        monkeypatch.setenv("POSTGRES_SSLMODE", "")

        cfg_local = build_connection_kwargs()
        assert "dsn" not in cfg_local
        assert cfg_local["host"] == "localhost"
        assert cfg_local["port"] == 5432
        assert cfg_local["dbname"] == "sap_traceability_bridge"
        assert "sslmode" not in cfg_local

        # 4. Local/custom host honors explicit POSTGRES_SSLMODE when set
        monkeypatch.setenv("POSTGRES_SSLMODE", "require")
        cfg_local_ssl = build_connection_kwargs()
        assert cfg_local_ssl["sslmode"] == "require"

    def test_tc_cld_02_render_yaml_valid_and_secret_safe(self) -> None:
        assert RENDER_YAML_PATH.exists(), "render.yaml must exist at repository root"
        spec = yaml.safe_load(RENDER_YAML_PATH.read_text(encoding="utf-8"))
        assert isinstance(spec, dict)
        services = spec.get("services")
        assert isinstance(services, list) and len(services) == 1

        svc = services[0]
        assert svc["type"] == "web"
        assert svc["name"] == "sap-vietnam-traceability-bridge"
        assert svc["runtime"] == "python"
        assert svc["plan"] == "free"
        assert svc["region"] == "singapore"
        assert svc["healthCheckPath"] == "/health"
        assert "--proxy-headers" in svc["startCommand"]

        env_vars = {item["key"]: item for item in svc["envVars"]}
        assert env_vars["PYTHON_VERSION"]["value"] == "3.12.8"
        assert env_vars["AUTO_BOOTSTRAP_ON_STARTUP"]["value"] == "true"
        assert env_vars["POSTGRES_SSLMODE"]["value"] == "require"
        assert env_vars["GEMINI_MODEL"]["value"] == "gemini-3.5-flash-lite"
        assert env_vars["COPILOT_RATE_LIMIT_PER_MIN"]["value"] == "15"

        for secret_key in ("DATABASE_URL", "GEMINI_API_KEY", "PUBLIC_BASE_URL"):
            assert env_vars[secret_key].get("sync") is False
            assert "value" not in env_vars[secret_key]

    def test_tc_cld_03_public_qr_url_respects_forwarded_https(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("PUBLIC_BASE_URL", "")
        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            r_fwd = client.get(
                "/e-label",
                headers={
                    "X-Forwarded-Proto": "https",
                    "Host": "demo.onrender.com",
                },
            )
            assert r_fwd.status_code == 200
            assert 'data-qr-url="https://demo.onrender.com/e-label/08936012340013/FG20261103R01"' in r_fwd.text

            # PUBLIC_BASE_URL override strips trailing slash and takes precedence
            monkeypatch.setenv(
                "PUBLIC_BASE_URL",
                "https://sap-vietnam-traceability-bridge.onrender.com/",
            )
            r_env = client.get("/e-label")
            assert r_env.status_code == 200
            assert (
                'data-qr-url="https://sap-vietnam-traceability-bridge.onrender.com/e-label/08936012340013/FG20261103R01"'
                in r_env.text
            )

    def test_tc_cld_04_copilot_rate_limit_graceful_fallback(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        test_ip = "203.0.113.42"
        with copilot_mod._RATE_LIMIT_LOCK:
            copilot_mod._GEMINI_REQUEST_TIMESTAMPS.pop(test_ip, None)

        monkeypatch.setenv("COPILOT_RATE_LIMIT_PER_MIN", "2")
        monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyFakeRateLimitTestKey123456")
        monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

        call_counter = {"count": 0}

        def _fake_gemini_call(
            question: str,
            intent: Any,
            grounded_facts: dict[str, Any],
            api_key: str,
            model: str,
        ) -> str:
            call_counter["count"] += 1
            return f"Simulated Gemini Live response #{call_counter['count']} for {intent}"

        monkeypatch.setattr(copilot_mod, "_call_gemini_rest", _fake_gemini_call)

        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            headers = {"X-Forwarded-For": f"{test_ip}, 10.0.0.1"}
            payload = {"question": "Tóm tắt lỗi DQ hiện tại và hướng dẫn T-Code SAP?"}

            r1 = client.post("/api/v1/copilot/ask", json=payload, headers=headers)
            r2 = client.post("/api/v1/copilot/ask", json=payload, headers=headers)
            r3 = client.post("/api/v1/copilot/ask", json=payload, headers=headers)

            assert r1.status_code == 200 and r1.json()["mode_used"] == "gemini_live"
            assert r2.status_code == 200 and r2.json()["mode_used"] == "gemini_live"
            assert r3.status_code == 200 and r3.json()["mode_used"] == "deterministic_fallback"
            assert call_counter["count"] == 2
            assert "Offline Deterministic" in r3.json()["answer_markdown"]

    def test_tc_cld_05_health_endpoint_reports_db_ready(self) -> None:
        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            resp = client.get("/health")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ok"
            assert data["db_ready"] is True

    def test_tc_cld_06_qr_svg_has_viewbox_and_no_fixed_crop(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        render_origin = "https://sap-to-vietnam-traceability-bridge.onrender.com"
        monkeypatch.setenv("PUBLIC_BASE_URL", render_origin)

        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            r_index = client.get("/e-label")
            assert r_index.status_code == 200
            index_svgs = re.findall(r"<svg\b[^>]*>", r_index.text)
            assert len(index_svgs) >= 6
            for tag in index_svgs:
                assert 'viewBox="0 0 ' in tag, f"Missing viewBox on QR SVG: {tag}"
                assert 'preserveAspectRatio="xMidYMid meet"' in tag
                assert "width=" not in tag and "height=" not in tag
            assert f'data-qr-url="{render_origin}/e-label/08936012340013/FG20261103R01"' in r_index.text

            r_detail = client.get("/e-label/08936012340013/FG20261103R01")
            assert r_detail.status_code == 200
            detail_svgs = re.findall(r"<svg\b[^>]*>", r_detail.text)
            assert len(detail_svgs) >= 1
            for tag in detail_svgs:
                assert 'viewBox="0 0 ' in tag, f"Missing viewBox on detail QR SVG: {tag}"
                assert 'preserveAspectRatio="xMidYMid meet"' in tag
                assert "width=" not in tag and "height=" not in tag
            assert f'data-qr-url="{render_origin}/e-label/08936012340013/FG20261103R01"' in r_detail.text

    def test_tc_cld_07_txng_portal_and_gs1_digital_link_resolver(self) -> None:
        mock_state.e_labels.clear()
        expected_batches = (
            "FG20261103R01",
            "FG20261103R02",
            "FG20261104M01",
            "FG20261104R03",
            "FG20261105W01",
            "FG20261105W02",
        )
        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            r_portal = client.get("/txng-portal")
            assert r_portal.status_code == 200
            portal_html = r_portal.text
            for batch in expected_batches:
                assert batch in portal_html, f"Missing batch {batch} on /txng-portal"
            assert "account.txng.gov.vn" in portal_html
            for forbidden in PUBLIC_FORBIDDEN_FIELDS:
                assert forbidden not in portal_html.lower(), (
                    f"Forbidden field {forbidden!r} leaked on /txng-portal"
                )

            r_res = client.get("/01/08936012340020/10/FG20261103R02")
            assert r_res.status_code == 200
            res_html = r_res.text
            assert "08936012340020" in res_html
            assert "FG20261103R02" in res_html
            assert "account.txng.gov.vn" in res_html
            assert "Đã công bố trên Cổng Thông tin TXNG Quốc gia (Mock PoC)" in res_html
            for forbidden in PUBLIC_FORBIDDEN_FIELDS:
                assert forbidden not in res_html.lower(), (
                    f"Forbidden field {forbidden!r} leaked on /01/08936012340020/10/FG20261103R02"
                )

            r_elabel = client.get("/e-label/08936012340020/FG20261103R02")
            assert r_elabel.status_code == 200
            assert "/01/08936012340020/10/FG20261103R02" in r_elabel.text

    def test_tc_cld_08_gs1_resolver_shows_recalled_banner(self) -> None:
        with TestClient(mock_app, base_url=MOCK_BASE_URL) as client:
            r_clean = client.post("/portal/run-preset", data={"mode": "clean"})
            assert r_clean.status_code == 200

            r_recall = client.post(
                "/portal/recall",
                data={
                    "batch_uid": "FG-DF-RED-250G#FG20261103R01",
                    "reason": "Kiểm thử cảnh báo thu hồi trên GS1 Digital Link Resolver (TC_CLD_08).",
                },
            )
            assert r_recall.status_code == 200

            r_res = client.get("/01/08936012340013/10/FG20261103R01")
            assert r_res.status_code == 200
            html = r_res.text
            assert "CẢNH BÁO THU HỒI SẢN PHẨM" in html
            assert "RECALLED" in html
            assert "1800-893-2026" in html
            for forbidden in PUBLIC_FORBIDDEN_FIELDS:
                assert forbidden not in html.lower(), (
                    f"Forbidden field {forbidden!r} leaked on RECALLED GS1 Resolver page"
                )

            r_missing = client.get("/01/08936012340013/10/NONEXISTENT-LOT")
            assert r_missing.status_code == 404
