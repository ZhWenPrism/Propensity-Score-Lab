from contextlib import closing
import json
import tracemalloc

from _support import ServerCase, payload


class ExportMemoryTest(ServerCase):
    def test_full_export_does_not_materialize_all_saved_answers(self):
        value = payload()
        value["answers"] = [dict(id="q" + str(i), layers=["evidence"], reason="A" * 400) for i in range(12)]
        serialized = json.dumps(self.app.validate(value), ensure_ascii=False)
        with closing(self.app.db()) as con:
            with con:
                con.executemany("INSERT INTO submissions (created_at,name,agency,payload) VALUES (?,?,?,?)",
                    (("2026-12-19T00:00:00Z", "Example", "fda", serialized) for _ in range(2000)))
        received = lines = 0
        try:
            tracemalloc.start()
            with self.client.open(self.base + "/api/submissions.csv?key=example-key", timeout=30) as response:
                expected = int(response.headers["Content-Length"])
                first = True
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    if first:
                        self.assertTrue(chunk.startswith(b"\xef\xbb\xbf"))
                        first = False
                    received += len(chunk)
                    lines += chunk.count(b"\n")
            _, peak = tracemalloc.get_traced_memory()
            self.assertEqual(received, expected)
            self.assertEqual(lines, 2001)
            self.assertGreater(received, 8_000_000)
            self.assertLess(peak, 8 * 1024 * 1024)
        finally:
            tracemalloc.stop()
