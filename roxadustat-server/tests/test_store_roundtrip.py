import csv
import io
import json
from contextlib import closing
from _support import ServerCase, payload

class StoreRoundtripTest(ServerCase):
    def test_submission_id_payload_and_export_survive_the_storage_boundary(self):
        value=payload()
        value["name"]="Example, quoted"
        status,body=self.request("/api/submit",value)
        self.assertEqual(status,200)
        identifier=json.loads(body)["id"]
        with closing(self.app.db()) as connection:
            saved=connection.execute("SELECT payload FROM submissions WHERE id=?",(identifier,)).fetchone()
        self.assertEqual(json.loads(saved[0]),self.app.validate(value))
        status,body=self.request("/api/submissions.csv?key=example-key")
        self.assertEqual(status,200)
        rows=list(csv.reader(io.StringIO(body.decode("utf-8-sig"))))
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[1][1],value["name"])
        self.assertIn("q1 选择",rows[0])
