"""Fast backend API checks that do not load the heavy AI checkpoints."""

from __future__ import annotations

import unittest
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import backend.app.routes.analyses as analysis_routes
from backend.app.database import Base, get_db
from backend.app.main import app


class AnalysisApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
        )
        Base.metadata.create_all(self.engine)

        def override_database():
            database = self.session_factory()
            try:
                yield database
            finally:
                database.close()

        app.dependency_overrides[get_db] = override_database
        self.original_runner = analysis_routes.run_analysis
        analysis_routes.run_analysis = lambda analysis_id: None
        self.client = TestClient(app)
        self.client.__enter__()
        self.created_paths: list[Path] = []

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)
        analysis_routes.run_analysis = self.original_runner
        app.dependency_overrides.clear()
        for path in self.created_paths:
            path.unlink(missing_ok=True)
        self.engine.dispose()

    def authenticated_headers(self) -> dict[str, str]:
        registration = self.client.post(
            "/auth/register",
            json={
                "full_name": "Test Investigator",
                "email": "investigator@example.com",
                "role": "Researcher",
                "password": "Strong#Pass1",
            },
        )
        self.assertEqual(registration.status_code, 201)
        login = self.client.post(
            "/auth/login",
            json={"email": "investigator@example.com", "password": "Strong#Pass1"},
        )
        self.assertEqual(login.status_code, 200)
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    def test_authenticated_upload_history_and_dashboard(self) -> None:
        headers = self.authenticated_headers()
        image = Image.new("RGB", (32, 32), "white")
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        upload = self.client.post(
            "/analyses",
            headers=headers,
            files={"image": ("test.png", buffer.getvalue(), "image/png")},
        )
        self.assertEqual(upload.status_code, 202, upload.text)
        analysis_id = upload.json()["id"]
        with self.session_factory() as database:
            from backend.app.models import Analysis

            row = database.get(Analysis, analysis_id)
            self.assertIsNotNone(row)
            self.created_paths.append(Path(row.image_path))
        self.assertEqual(self.client.get("/analyses", headers=headers).status_code, 200)
        self.assertEqual(
            self.client.get(f"/analyses/{analysis_id}", headers=headers).status_code,
            200,
        )
        dashboard = self.client.get("/analyses/dashboard", headers=headers)
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.json()["total_analyses"], 1)

    def test_analysis_routes_require_authentication(self) -> None:
        self.assertEqual(self.client.get("/analyses").status_code, 401)

    def test_invalid_image_is_rejected(self) -> None:
        headers = self.authenticated_headers()
        response = self.client.post(
            "/analyses",
            headers=headers,
            files={"image": ("fake.png", b"not-an-image", "image/png")},
        )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
