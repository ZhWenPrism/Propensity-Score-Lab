import contextlib
import io
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import Mock, patch
import test_startup_preflight as fixture


class StartupBindFailure(unittest.TestCase):
    def test_occupied_port_does_not_create_submission_storage(self):
        with tempfile.TemporaryDirectory() as folder, socket.socket() as occupied:
            app = fixture.StartupPreflightTests().configure(Path(folder))
            app.HOST = "127.0.0.1"
            occupied.bind((app.HOST, 0))
            occupied.listen()
            with self.assertRaises(OSError), contextlib.redirect_stdout(io.StringIO()):
                app.main([str(occupied.getsockname()[1])])
            self.assertFalse(Path(app.DATA_DIR).exists())

    def test_database_failure_closes_the_reserved_listener(self):
        with tempfile.TemporaryDirectory() as folder:
            app = fixture.StartupPreflightTests().configure(Path(folder))
            listener = Mock()
            with patch.object(app, "Server", return_value=listener), \
                 patch.object(app, "db", side_effect=OSError("storage failed")):
                with self.assertRaisesRegex(OSError, "storage failed"):
                    app.main(["0"])
            listener.server_close.assert_called_once_with()
            listener.serve_forever.assert_not_called()
