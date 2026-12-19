from contextlib import closing
import json
import sqlite3
import unittest
from unittest.mock import patch

import _support


class DatabaseErrorResponseTests(_support.ServerCase):
    def test_failed_write_returns_json_and_can_be_retried(self):
        with patch.object(self.app, "db", side_effect=sqlite3.OperationalError("private path")):
            status, body = self.request("/api/submit", _support.payload())
        self.assertEqual(status, 503)
        self.assertEqual(json.loads(body), {"ok": False, "error": "storage"})
        self.assertEqual(self.request("/api/submit", _support.payload())[0], 200)
        with closing(self.app.db()) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM submissions").fetchone()[0], 1)

    def test_export_failure_does_not_expose_database_details(self):
        with patch.object(self.app, "export_file", side_effect=sqlite3.DatabaseError("private path")):
            status, body = self.request("/api/submissions.csv?key=example-key")
            head_status, head_body = self.request("/api/submissions.csv?key=example-key", method="HEAD")
        self.assertEqual(status, 503)
        self.assertEqual(json.loads(body), {"ok": False, "error": "storage"})
        self.assertEqual((head_status, head_body), (503, b""))
        self.assertEqual(self.request("/api/submissions.csv?key=example-key")[0], 200)

    def test_export_authentication_still_precedes_storage_access(self):
        with patch.object(self.app, "export_file") as export:
            self.assertEqual(self.request("/api/submissions.csv?key=wrong")[0], 403)
        export.assert_not_called()


if __name__ == "__main__":
    unittest.main()
