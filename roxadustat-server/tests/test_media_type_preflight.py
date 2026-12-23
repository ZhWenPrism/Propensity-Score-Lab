from email.message import Message
import socket
import unittest
from unittest.mock import Mock
from _support import load_server

class MediaTypePreflightTest(unittest.TestCase):
    def test_unsupported_media_type_does_not_wait_for_a_body(self):
        app=load_server()
        handler=object.__new__(app.Handler)
        handler.path="/api/submit"
        handler.headers=Message()
        handler.headers["Content-Length"]="10"
        handler.headers["Content-Type"]="text/plain"
        handler.rfile=Mock()
        handler.rfile.read.side_effect=socket.timeout()
        handler.send_json=Mock()
        handler.do_POST()
        handler.send_json.assert_called_once_with(415, {"ok":False,"error":"media_type"})
        handler.rfile.read.assert_not_called()
