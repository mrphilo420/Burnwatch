"""Extraction and validation tests for the upload path."""

import io
import unittest

import docx

import docutils


class UploadValidationTests(unittest.TestCase):
    def test_accepts_supported_extensions(self):
        for name in ("a.txt", "a.md", "a.pdf", "a.docx"):
            ok, err = docutils.validate(name, b"x")
            self.assertTrue(ok, name)
            self.assertIsNone(err)

    def test_rejects_unsupported_empty_and_oversized(self):
        ok, err = docutils.validate("a.exe", b"x")
        self.assertFalse(ok)
        self.assertIn("Unsupported", err)
        ok, err = docutils.validate("a.txt", b"")
        self.assertFalse(ok)
        ok, err = docutils.validate("a.txt", b"x" * (20 * 1024 * 1024 + 1))
        self.assertFalse(ok)

    def test_docx_paragraph_and_table_text(self):
        document = docx.Document()
        document.add_paragraph("Paragraph text for extraction.")
        table = document.add_table(rows=1, cols=1)
        table.cell(0, 0).text = "Table cell text."
        buffer = io.BytesIO()
        document.save(buffer)
        text = docutils.extract_text("sample.docx", buffer.getvalue())
        self.assertIn("Paragraph text for extraction.", text)
        self.assertIn("Table cell text.", text)

    def test_plain_text_and_markdown(self):
        self.assertEqual(docutils.extract_text("a.txt", b"hello world"), "hello world")
        self.assertIn("hello", docutils.extract_text("a.md", b"# hello\n\nbody"))


if __name__ == "__main__":
    unittest.main()
