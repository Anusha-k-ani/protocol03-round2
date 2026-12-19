"""Edit and delete an uploaded notice without touching the demo database."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import app as notice_app  # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")


class ManageNoticeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        notice_app.DB_PATH = os.path.join(self.tmp.name, "noticewise.db")
        notice_app.UPLOAD_DIR = os.path.join(self.tmp.name, "uploads")
        os.makedirs(notice_app.UPLOAD_DIR, exist_ok=True)
        notice_app.init_db()
        self.client = notice_app.app.test_client()
        if not os.path.exists(os.path.join(SAMPLES, "exam_registration.pdf")):
            from make_samples import main
            main()

    def tearDown(self):
        self.tmp.cleanup()

    def test_edit_and_delete_uploaded_notice(self):
        with open(os.path.join(SAMPLES, "exam_registration.pdf"), "rb") as handle:
            created = self.client.post(
                "/api/notices",
                data={"file": (handle, "exam_registration.pdf")},
                content_type="multipart/form-data",
            )
        self.assertEqual(created.status_code, 200)
        notice = created.get_json()["notice"]
        notice_id = notice["id"]
        date_id = notice["dates"][0]["id"]
        task_id = notice["tasks"][0]["id"]

        edited = self.client.patch(
            f"/api/notices/{notice_id}",
            json={
                "title": "Corrected exam notice",
                "dates": [{"id": date_id, "label": "Corrected deadline", "date": "2027-01-20", "end_date": ""}],
                "tasks": [{"id": task_id, "text": "Register on the portal"}],
            },
        )
        self.assertEqual(edited.status_code, 200)
        payload = edited.get_json()["notice"]
        self.assertEqual(payload["title"], "Corrected exam notice")
        changed = next(item for item in payload["dates"] if item["id"] == date_id)
        self.assertEqual(changed["date"], "2027-01-20")
        self.assertEqual(changed["label"], "Corrected deadline")
        self.assertTrue(changed["user_verified"])
        self.assertEqual(next(item for item in payload["tasks"] if item["id"] == task_id)["text"], "Register on the portal")

        deleted = self.client.delete(f"/api/notices/{notice_id}")
        self.assertEqual(deleted.status_code, 200)
        missing = self.client.get(f"/api/notices/{notice_id}")
        self.assertEqual(missing.status_code, 404)
        listed = self.client.get("/api/notices").get_json()["notices"]
        self.assertFalse(any(item["id"] == notice_id for item in listed))


if __name__ == "__main__":
    unittest.main()
