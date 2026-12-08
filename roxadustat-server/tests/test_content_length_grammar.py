from contextlib import closing
import http.client
import json
import socket
import unittest

import _support


class ContentLengthGrammarTests(_support.ServerCase):
    def post_length(self, length):
        body = json.dumps(_support.payload()).encode("utf-8")
        header = ("POST /api/submit HTTP/1.0\r\nHost: localhost\r\n"
                  "Content-Type: application/json\r\nContent-Length: " + length + "\r\n\r\n")
        with socket.create_connection(self.server.server_address, timeout=3) as connection:
            connection.sendall(header.encode("latin-1") + body)
            response = http.client.HTTPResponse(connection)
            response.begin()
            return response.status, json.loads(response.read())

    def test_python_numeric_syntax_and_non_http_whitespace_are_rejected(self):
        size = str(len(json.dumps(_support.payload()).encode("utf-8")))
        for value in ("+" + size, size[0] + "_" + size[1:], "\xa0" + size, size + "\xa0"):
            with self.subTest(value=value):
                status, body = self.post_length(value)
                self.assertEqual(status, 413)
                self.assertEqual(body, {"ok": False, "error": "size"})
        with closing(self.app.db()) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM submissions").fetchone()[0], 0)

    def test_leading_zeroes_and_http_whitespace_remain_valid(self):
        size = str(len(json.dumps(_support.payload()).encode("utf-8")))
        self.assertEqual(self.post_length("\t00" + size + " \t")[0], 200)


if __name__ == "__main__":
    unittest.main()
