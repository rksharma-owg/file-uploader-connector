import csv
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from main import CsvUploader


class CsvChunkSizeTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "input.csv"
        self.uploader = object.__new__(CsvUploader)
        self.uploader.CSV_PATH = str(self.path)
        self.uploader.HEADER = 1
        self.uploader.MAX_CHUNK_SIZE = 32
        self.uploader.EXECUTION_UUID = "test"
        self.uploader.PROCESSED_DIR = "uploaded"

    def test_counts_serialized_utf8_rows_and_repeated_headers(self):
        header = ["id", "name"]
        rows = [["A", "uno, café\ntwice"], ["B", "three"], ["C", "four"]]
        with self.path.open("w", encoding="utf-8", newline="") as fixture:
            csv.writer(fixture).writerows([header, *rows])
        uploads = []

        def capture(filename, directory, index, last_chunk):
            path = Path(directory) / filename
            with path.open(encoding="utf-8", newline="") as chunk:
                uploads.append((index, last_chunk, path.stat().st_size, list(csv.reader(chunk))))
            return True

        with patch.object(self.uploader, "upload_csv_file", side_effect=capture):
            self.assertTrue(self.uploader.process_and_upload_chunks())

        self.assertEqual([(index, last) for index, last, _, _ in uploads],
                         [(1, False), (2, True)])
        for _, _, size, records in uploads:
            self.assertLessEqual(size, 32)
            self.assertEqual(records[0], header)
        self.assertEqual([row for _, _, _, chunk in uploads for row in chunk[1:]], rows)

    def test_rejects_a_row_that_cannot_fit_with_the_header(self):
        self.path.write_text("id,name\nA," + "x" * 32 + "\n", encoding="utf-8")
        with patch.object(self.uploader, "upload_csv_file", return_value=True) as upload:
            self.assertFalse(self.uploader.process_and_upload_chunks())
        upload.assert_not_called()
