"""Session auth and CSRF boundary tests."""

import os
import re
import tempfile
import unittest

from burnwatch import auth
from burnwatch.jobs import JobStore


class UserStoreTests(unittest.TestCase):
    def test_add_and_verify(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "users.sqlite3")
            auth.add_user("alice", "secret", path)
            self.assertTrue(auth.verify("alice", "secret", path))
            self.assertFalse(auth.verify("alice", "wrong", path))
            self.assertFalse(auth.verify("nobody", "secret", path))


class LoginFlowTests(unittest.TestCase):
    def test_login_sets_session_and_requires_csrf(self):
        import app as web
        with tempfile.TemporaryDirectory() as root:
            users = os.path.join(root, "users.sqlite3")
            auth.add_user("alice", "secret", users)
            old_auth, old_users = web.AUTH_REQUIRED, web.USERS_DB
            old_store, old_jobs = web.job_store, web.jobs
            old_cal = dict(web.calibration_state)
            web.AUTH_REQUIRED, web.USERS_DB = True, users
            web.job_store = JobStore(os.path.join(root, "jobs.sqlite3"))
            web.jobs = web.job_store.memory
            web.calibration_state.update(status="ready", detail="test")
            try:
                client = web.app.test_client()
                page = client.get("/login")
                token = re.search(r'name="_csrf" value="([^"]+)"', page.get_data(as_text=True)).group(1)
                login = client.post("/login", data={"username": "alice", "password": "secret",
                                                    "_csrf": token})
                self.assertEqual(login.status_code, 302)
                index = client.get("/")
                self.assertEqual(index.status_code, 200)
                csrf = re.search(r'name="csrf-token" content="([^"]+)"',
                                 index.get_data(as_text=True)).group(1)
                missing = client.post("/api/detect", json={"text": "word " * 40})
                self.assertEqual(missing.status_code, 403)
                accepted = client.post("/api/detect", json={"text": "word " * 40},
                                       headers={"X-CSRF-Token": csrf})
                self.assertEqual(accepted.status_code, 200)
            finally:
                web.AUTH_REQUIRED, web.USERS_DB = old_auth, old_users
                web.job_store, web.jobs = old_store, old_jobs
                web.calibration_state.clear()
                web.calibration_state.update(old_cal)
