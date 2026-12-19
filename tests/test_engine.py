"""Runnable checks for NoticeWise extraction. Fails if core logic breaks."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import NoticeError, build_ics, extract_document, process_notice  # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(os.path.join(SAMPLES, "exam_registration.pdf")):
            from make_samples import main
            main()

    def test_digital_pdf_extracts_without_ocr(self):
        result = process_notice(os.path.join(SAMPLES, "exam_registration.pdf"), "exam_registration.pdf")
        self.assertEqual(result["extraction_method"], "digital")
        self.assertIn("12 January 2027", result["plain_text"])
        dates = {d["date"] for d in result["dates"]}
        self.assertIn("2027-01-12", dates)
        self.assertIn("2027-01-15", dates)
        self.assertIn("2027-02-03", dates)
        self.assertTrue(any("register" in t["text"].lower() for t in result["tasks"]))
        self.assertTrue(any(d["category"] == "registration_deadline" for d in result["dates"]))
        self.assertTrue(result["summary"]["plain_english"])
        self.assertNotIn("invented", result["summary"]["plain_english"].lower())
        self.assertIn("B.Tech students of Semesters 3, 5 and 7", result["summary"]["audience"])
        self.assertNotIn("hereby informed", result["summary"]["audience"])
        self.assertIn("12 January 2027", result["summary"]["plain_english"])

    def test_scanned_pdf_uses_ocr(self):
        result = process_notice(os.path.join(SAMPLES, "exam_registration_scanned.pdf"), "exam_registration_scanned.pdf")
        self.assertIn(result["extraction_method"], {"ocr", "mixed"})
        self.assertTrue(result["plain_text"])
        dates = {d["date"] for d in result["dates"]}
        self.assertTrue({"2027-01-12", "2027-01-15", "2027-02-03"} & dates)

    def test_image_ocr(self):
        result = process_notice(os.path.join(SAMPLES, "fee_payment_photo.png"), "fee_payment_photo.png")
        self.assertEqual(result["extraction_method"], "ocr")
        self.assertIn("fee", result["plain_text"].lower())
        self.assertTrue(result["dates"])

    def test_ics_contains_events(self):
        result = process_notice(os.path.join(SAMPLES, "exam_timetable.pdf"), "exam_timetable.pdf")
        ics = build_ics(result["dates"])
        self.assertIn("BEGIN:VCALENDAR", ics)
        self.assertIn("BEGIN:VEVENT", ics)
        self.assertIn("20270203", ics)
        self.assertTrue(ics.endswith("END:VCALENDAR\r\n") or "END:VCALENDAR" in ics)

    def test_rejects_unsupported_and_empty(self):
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp:
            tmp.write(b"not a notice")
            path = tmp.name
        with self.assertRaises(NoticeError):
            extract_document(path, "notes.txt")
        os.unlink(path)
        empty = os.path.join(tempfile.gettempdir(), "empty-notice.pdf")
        open(empty, "wb").close()
        with self.assertRaises(NoticeError):
            extract_document(empty, "empty.pdf")
        os.unlink(empty)


if __name__ == "__main__":
    unittest.main()
