import os
import tempfile
import unittest
from app import create_app


class NotesAppTestCase(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE_URL": f"sqlite:///{self.db_path}",
        })
        self.client = self.app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def _register_and_login(self, username="kashish", email="kashish@example.com", password="Password123"):
        res = self.client.post("/api/auth/register", json={
            "username": username,
            "email": email,
            "password": password,
        })
        self.assertEqual(res.status_code, 201)
        data = res.get_json()
        return {"Authorization": f"Bearer {data['token']}"}

    def test_health_ready_and_metrics(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["status"], "healthy")

        ready = self.client.get("/ready")
        self.assertEqual(ready.status_code, 200)
        self.assertEqual(ready.get_json()["database"], "connected")

        metrics = self.client.get("/metrics")
        self.assertEqual(metrics.status_code, 200)
        self.assertIn(b"http_requests_total", metrics.data)
        self.assertIn(b"notes_created_total", metrics.data)

    def test_auth_registration_login_and_error_handling(self):
        # Unauthenticated API access returns 401 JSON
        unauth = self.client.get("/api/notes")
        self.assertEqual(unauth.status_code, 401)
        self.assertIn("error", unauth.get_json())

        # Invalid registration validation returns 400
        bad_reg = self.client.post("/api/auth/register", json={
            "username": "ab",
            "email": "not-an-email",
            "password": "123",
        })
        self.assertEqual(bad_reg.status_code, 400)

        # Register + duplicate check (409)
        self._register_and_login()
        dup = self.client.post("/api/auth/register", json={
            "username": "kashish",
            "email": "kashish@example.com",
            "password": "Password123",
        })
        self.assertEqual(dup.status_code, 409)

        # Wrong password login returns 401
        bad_login = self.client.post("/api/auth/login", json={
            "username": "kashish",
            "password": "WrongPassword",
        })
        self.assertEqual(bad_login.status_code, 401)

        # Valid login returns Bearer token
        ok_login = self.client.post("/api/auth/login", json={
            "username": "kashish",
            "password": "Password123",
        })
        self.assertEqual(ok_login.status_code, 200)
        self.assertIn("token", ok_login.get_json())

    def test_notes_crud_and_isolation(self):
        headers_a = self._register_and_login("alice", "alice@example.com", "Secret123")

        # Create note
        create_res = self.client.post("/api/notes", json={
            "title": "DevOps Pipeline Checklist",
            "content": "Configure Jenkins, Docker, K8s, Ansible, Terraform, Prometheus, Fluentd, ArgoCD.",
            "category": "DevOps",
            "is_pinned": True,
        }, headers=headers_a)
        self.assertEqual(create_res.status_code, 201)
        note_id = create_res.get_json()["note"]["id"]

        # Read list & single
        list_res = self.client.get("/api/notes?category=DevOps&q=Jenkins", headers=headers_a)
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(list_res.get_json()["count"], 1)

        get_res = self.client.get(f"/api/notes/{note_id}", headers=headers_a)
        self.assertEqual(get_res.status_code, 200)
        self.assertTrue(get_res.get_json()["note"]["is_pinned"])

        # Update note
        upd_res = self.client.put(f"/api/notes/{note_id}", json={
            "title": "DevOps Pipeline Updated",
            "content": "Verified Blue-Green deployment.",
            "category": "Work",
            "is_pinned": False,
        }, headers=headers_a)
        self.assertEqual(upd_res.status_code, 200)
        self.assertEqual(upd_res.get_json()["note"]["title"], "DevOps Pipeline Updated")

        # User isolation: another user cannot read/delete Alice's note
        headers_b = self._register_and_login("bob", "bob@example.com", "Secret123")
        self.assertEqual(self.client.get(f"/api/notes/{note_id}", headers=headers_b).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/notes/{note_id}", headers=headers_b).status_code, 404)

        # Delete note
        del_res = self.client.delete(f"/api/notes/{note_id}", headers=headers_a)
        self.assertEqual(del_res.status_code, 200)
        self.assertEqual(self.client.get(f"/api/notes/{note_id}", headers=headers_a).status_code, 404)

    def test_validation_and_web_routes(self):
        headers = self._register_and_login()
        # Missing title -> 400
        res = self.client.post("/api/notes", json={"title": "", "content": "Body"}, headers=headers)
        self.assertEqual(res.status_code, 400)

        # Non-existent endpoint -> 404 JSON
        missing = self.client.get("/api/does-not-exist", headers=headers)
        self.assertEqual(missing.status_code, 404)

        # Web dashboard renders after login
        web_res = self.client.get("/")
        self.assertEqual(web_res.status_code, 200)
        self.assertIn(b"Your Notes", web_res.data)


if __name__ == "__main__":
    unittest.main()
