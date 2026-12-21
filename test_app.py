import io
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, UploadFile

import app


class DocumentTests(unittest.TestCase):
    def upload(self, name="example.pdf", content=b"%PDF-1.3"):
        return UploadFile(filename=name, file=io.BytesIO(content))

    @patch.object(app.elasticsearch, "index")
    @patch.object(app.converter, "convert")
    def test_ingests_and_indexes(self, convert, index):
        convert.return_value.document.export_to_markdown.return_value = "solar garden"
        index.return_value = {"_id": "123"}
        upload = self.upload("../example.pdf")

        result = app.add_document(upload)

        self.assertEqual(result, {"index": "documents", "id": "123", "filename": "example.pdf"})
        index.assert_called_once_with(
            index="documents",
            document={"filename": "example.pdf", "content": "solar garden"},
            refresh="wait_for",
        )
        self.assertFalse(Path(convert.call_args.args[0]).exists())
        self.assertTrue(upload.file.closed)

    def test_rejects_non_pdf(self):
        with self.assertRaises(HTTPException) as error:
            app.add_document(self.upload("example.txt"))
        self.assertEqual(error.exception.status_code, 400)

    @patch.object(app, "MAX_PDF_BYTES", 3)
    def test_rejects_large_pdf(self):
        upload = self.upload()
        with self.assertRaises(HTTPException) as error:
            app.add_document(upload)
        self.assertEqual(error.exception.status_code, 413)
        self.assertTrue(upload.file.closed)

    @patch.object(app.converter, "convert", side_effect=ValueError("invalid"))
    def test_conversion_failure(self, convert):
        with self.assertRaises(HTTPException) as error:
            app.add_document(self.upload())
        self.assertEqual(error.exception.status_code, 422)

    @patch.object(app.elasticsearch, "index", side_effect=RuntimeError("unavailable"))
    @patch.object(app.converter, "convert")
    def test_index_failure(self, convert, index):
        with self.assertRaises(HTTPException) as error:
            app.add_document(self.upload())
        self.assertEqual(error.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
