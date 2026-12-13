import contextlib
import http.client
import io
import json
from pathlib import Path
import socket
from unittest.mock import patch
from _support import ServerCase, payload, load_server


class RequestTimeout(ServerCase):
    def test_stalled_body_times_out_without_storing_a_submission(self):
        with patch.object(self.app, "REQUEST_TIMEOUT", .1, create=True):
            connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=2)
            try:
                connection.putrequest("POST", "/api/submit")
                connection.putheader("Content-Type", "application/json")
                connection.putheader("Content-Length", "100")
                connection.endheaders()
                connection.send(b"{")
                response = connection.getresponse()
                self.assertEqual(response.status, 408)
                self.assertEqual(json.loads(response.read())["error"], "timeout")
            finally:
                connection.close()
        self.assertFalse(Path(self.app.DB).exists())
        self.assertEqual(self.request("/api/submit", payload())[0], 200)

    def test_stalled_headers_do_not_hold_a_handler_forever(self):
        with patch.object(self.app, "REQUEST_TIMEOUT", .1, create=True):
            with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=2) as client:
                client.sendall(b"GET /api/health HTTP/1.0\r\n")
                self.assertEqual(client.recv(1024), b"")


    def test_timeout_logging_accepts_a_connection_without_a_request_line(self):
        app = load_server()
        handler = object.__new__(app.Handler)
        handler.log_date_time_string = lambda: "clock"
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            handler.log_message("Request timed out")
        self.assertIn("clock", output.getvalue())
