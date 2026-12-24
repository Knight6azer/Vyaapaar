"""Integration tests for FastAPI routes in backend/main.py."""

import os
import tempfile
import unittest
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend import auth, database, main, models


class TestFastApiIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        db_path = os.path.join(self.tmp_dir.name, "test_api.db")
        self.engine = create_engine(
            f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
        )
        models.Base.metadata.create_all(bind=self.engine)
        self.TestingSessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=self.engine
        )

        def override_get_db():
            db = self.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        main.app.dependency_overrides[database.get_db] = override_get_db
        self.client = TestClient(main.app)

    def tearDown(self):
        main.app.dependency_overrides.clear()
        self.engine.dispose()
        self.tmp_dir.cleanup()

    def _register_and_login(self, email: str, password: str = "StrongPass1!", name: str = "Tester"):
        reg = self.client.post(
            "/register",
            json={"email": email, "password": password, "name": name, "company": "Test Co"},
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        tok = self.client.post(
            "/token",
            data={"username": email, "password": password},
        )
        self.assertEqual(tok.status_code, 200, tok.text)
        return tok.json()["access_token"]

    def test_health_and_root(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

    def test_registration_validation_and_duplicate_rejection(self):
        weak = self.client.post(
            "/register",
            json={"email": "weak@example.com", "password": "password", "name": "Weak"},
        )
        self.assertEqual(weak.status_code, 400)

        first = self.client.post(
            "/register",
            json={"email": "dup@example.com", "password": "StrongPass1!", "name": "First"},
        )
        self.assertEqual(first.status_code, 201)

        dup = self.client.post(
            "/register",
            json={"email": "DUP@example.com", "password": "StrongPass1!", "name": "Second"},
        )
        self.assertEqual(dup.status_code, 400)

    def test_auth_guards_reject_missing_invalid_and_expired_tokens(self):
        self.assertEqual(self.client.get("/business-data").status_code, 401)
        self.assertEqual(
            self.client.get("/business-data", headers={"Authorization": "Bearer bad-token"}).status_code,
            401,
        )
        expired = auth.create_access_token(
            {"sub": "nobody@example.com"},
            expires_delta=timedelta(seconds=-10),
        )
        self.assertEqual(
            self.client.get("/business-data", headers={"Authorization": f"Bearer {expired}"}).status_code,
            401,
        )

    def test_cross_user_isolation_and_crud_endpoints(self):
        token_a = self._register_and_login("alice@example.com", name="Alice")
        token_b = self._register_and_login("bob@example.com", name="Bob")
        headers_a = {"Authorization": f"Bearer {token_a}"}
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # Business data CRUD
        created = self.client.post(
            "/business-data",
            json={"data_type": "Sales", "data": {"value": 500, "region": "North"}},
            headers=headers_a,
        )
        self.assertEqual(created.status_code, 201)
        rec_id = created.json()["id"]

        self.assertEqual(len(self.client.get("/business-data", headers=headers_a).json()), 1)
        self.assertEqual(len(self.client.get("/business-data", headers=headers_b).json()), 0)
        self.assertEqual(self.client.delete(f"/business-data/{rec_id}", headers=headers_b).status_code, 404)
        self.assertEqual(self.client.delete(f"/business-data/{rec_id}", headers=headers_a).status_code, 204)

        # Predictions CRUD
        pred = self.client.post(
            "/predictions",
            json={
                "name": "API Forecast",
                "model_type": "Linear Regression",
                "target_column": "value",
                "input_data": {
                    "values": [{"month": i, "value": 100 + i * 25} for i in range(1, 11)]
                },
            },
            headers=headers_a,
        )
        self.assertEqual(pred.status_code, 201, pred.text)
        body = pred.json()
        self.assertEqual(body["status"], "completed")
        self.assertEqual(body["output_data"]["target_column"], "value")
        pred_id = body["id"]

        self.assertEqual(len(self.client.get("/predictions", headers=headers_b).json()), 0)
        self.assertEqual(self.client.delete(f"/predictions/{pred_id}", headers=headers_b).status_code, 404)

        # Feedback validation
        bad_fb = self.client.post(
            "/feedback",
            json={"type": "invalid_type", "rating": 5},
            headers=headers_a,
        )
        self.assertEqual(bad_fb.status_code, 422)

        ok_fb = self.client.post(
            "/feedback",
            json={"type": "suggestion", "rating": 4, "message": "Great tool"},
            headers=headers_a,
        )
        self.assertEqual(ok_fb.status_code, 201)

        # Integrations metadata & toggle
        integ = self.client.post(
            "/integrations",
            json={"service": "Slack", "config": {"source": "marketplace"}},
            headers=headers_a,
        )
        self.assertEqual(integ.status_code, 201)
        integ_id = integ.json()["id"]
        self.assertEqual(
            self.client.patch(f"/integrations/{integ_id}/toggle", headers=headers_b).status_code,
            404,
        )
        toggled = self.client.patch(f"/integrations/{integ_id}/toggle", headers=headers_a)
        self.assertEqual(toggled.status_code, 200)
        self.assertFalse(toggled.json()["is_active"])

        # Stats endpoint
        stats = self.client.get("/stats", headers=headers_a)
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.json()["total_predictions"], 1)

    def test_cors_does_not_allow_unlisted_origin(self):
        resp = self.client.options(
            "/health",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        self.assertNotIn("access-control-allow-origin", {k.lower() for k in resp.headers.keys()})

    def test_oversized_request_rejected_with_413(self):
        resp = self.client.post(
            "/register",
            content=b"{}",
            headers={"Content-Type": "application/json", "Content-Length": str(3 * 1024 * 1024)},
        )
        self.assertEqual(resp.status_code, 413)


if __name__ == "__main__":
    unittest.main()
