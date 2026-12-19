import json
from unittest.mock import patch

from _support import ServerCase


class ExportIOFailureTest(ServerCase):
    def test_temporary_export_failure_returns_a_storage_error_and_can_be_retried(self):
        for method in ("GET", "HEAD"):
            with self.subTest(method=method), patch.object(self.app, "export_file",
                                                          side_effect=OSError("private temporary path")):
                status, body = self.request("/api/submissions.csv?key=example-key", method=method)
                self.assertEqual(status, 503)
                self.assertNotIn(b"private temporary path", body)
                if method == "GET":
                    self.assertEqual(json.loads(body), {"ok": False, "error": "storage"})
                else:
                    self.assertEqual(body, b"")
        self.assertEqual(self.request("/api/submissions.csv?key=example-key")[0], 200)

    def test_read_failure_after_headers_closes_the_truncated_export(self):
        from contextlib import contextmanager
        from http.client import IncompleteRead
        import io
        class BrokenReader(io.BytesIO):
            def read(self, size=-1):
                raise OSError("temporary read failure")
        @contextmanager
        def export():
            with BrokenReader(b"content") as output:
                yield output
        with patch.object(self.app, "export_file", export):
            with self.client.open(self.base + "/api/submissions.csv?key=example-key", timeout=3) as response:
                self.assertEqual(response.status, 200)
                with self.assertRaises(IncompleteRead):
                    response.read()
