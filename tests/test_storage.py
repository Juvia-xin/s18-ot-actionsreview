import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta

from report_storage import ReportStorage


class ReportStorageTests(unittest.TestCase):
    def test_temp_cleanup_and_formal_listing(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = ReportStorage(directory, temp_ttl_hours=24)
            old = storage.write_json("temp_old.json", {"gen_time": "2026-07-20"})
            timestamp = (datetime.now() - timedelta(hours=25)).timestamp()
            os.utime(old, (timestamp, timestamp))
            storage.write_json("temp_new.json", {"gen_time": "2026-07-22"})
            storage.write_json("formal.json", {"game_name": "测试", "gen_time": "2026-07-22"})
            self.assertEqual(1, storage.cleanup_expired_temps())
            self.assertFalse(old.exists())
            self.assertEqual(["formal"], [r["report_id"] for r in storage.list_reports()])

    def test_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            storage = ReportStorage(directory)
            with self.assertRaises(ValueError):
                storage.write_json("../outside.json", {})


if __name__ == "__main__":
    unittest.main()
