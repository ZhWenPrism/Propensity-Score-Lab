import socket
import unittest

from _support import ServerCase


class RequestParsingTests(ServerCase):
    def raw_request(self, request):
        with socket.create_connection(self.server.server_address, timeout=2) as client:
            client.sendall(request)
            client.shutdown(socket.SHUT_WR)
            chunks = []
            while True:
                chunk = client.recv(4096)
                if not chunk:
                    break
                chunks.append(chunk)
        return b"".join(chunks)

    def test_bad_request_lines_receive_a_complete_error_response(self):
        response = self.raw_request(b"GET /api/health EXTRA HTTP/1.1\r\nHost: localhost\r\n\r\n")
        self.assertTrue(response.startswith(b"HTTP/1.0 400"), response[:100])
        self.assertIn(b"\r\n\r\n", response)

    def test_invalid_absolute_targets_do_not_crash_get_head_or_post(self):
        for method in ("GET", "HEAD", "POST"):
            with self.subTest(method=method):
                request = (method + " http://[bad/ HTTP/1.1\r\nHost: localhost\r\nContent-Length: 0\r\n\r\n").encode()
                response = self.raw_request(request)
                self.assertTrue(response.startswith(b"HTTP/1.0 400"), response[:100])
        self.assertEqual(self.request("/api/health")[0], 200)


if __name__ == "__main__":
    unittest.main()
