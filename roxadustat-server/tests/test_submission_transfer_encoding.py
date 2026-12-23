from contextlib import closing
import http.client
import json
import socket
from _support import ServerCase, payload

class TransferEncodingTest(ServerCase):
    def test_transfer_encoding_cannot_be_ignored_in_favour_of_content_length(self):
        body=json.dumps(payload()).encode("utf-8")
        for encoding in ("chunked", "identity", ""):
            with self.subTest(encoding=encoding):
                header=("POST /api/submit HTTP/1.0\r\nHost: localhost\r\n"
                        "Content-Type: application/json\r\nTransfer-Encoding: "+encoding+
                        "\r\nContent-Length: "+str(len(body))+"\r\n\r\n")
                with socket.create_connection(self.server.server_address,timeout=3) as connection:
                    connection.sendall(header.encode("ascii")+body)
                    response=http.client.HTTPResponse(connection)
                    response.begin()
                    self.assertEqual(response.status,400)
                    self.assertEqual(json.loads(response.read()),{"ok":False,"error":"invalid"})
        with closing(self.app.db()) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM submissions").fetchone()[0],0)

    def test_fixed_length_json_submissions_remain_supported(self):
        self.assertEqual(self.request("/api/submit",payload())[0],200)
