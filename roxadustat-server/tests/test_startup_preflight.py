import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import _support


class StartupPreflightTests(unittest.TestCase):
    def configure(self, root, site=True):
        app = _support.load_server()
        app.SITE_DIR = str(root / "site")
        app.DATA_DIR = str(root / "data")
        app.DB = str(root / "data" / "submissions.db")
        if site:
            Path(app.SITE_DIR).mkdir()
            (Path(app.SITE_DIR) / "index.html").write_text("Example", encoding="utf-8")
        return app

    def test_invalid_port_does_not_create_data(self):
        for port in ("-1", "65536"):
            with self.subTest(port=port), tempfile.TemporaryDirectory() as folder:
                app = self.configure(Path(folder))
                with patch.object(app, "Server") as server, contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaises(ValueError):
                        app.main([port])
                server.assert_not_called()
                self.assertFalse(Path(app.DATA_DIR).exists())

    def test_missing_site_does_not_create_database(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.configure(Path(folder), site=False)
            with self.assertRaises(SystemExit):
                app.main(["0"])
            self.assertFalse(Path(app.DATA_DIR).exists())

    def test_ephemeral_port_is_reported_and_listener_is_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            app = self.configure(Path(folder))
            listener = Mock(server_address=("127.0.0.1", 43123))
            listener.serve_forever.side_effect = KeyboardInterrupt
            output = io.StringIO()
            with patch.object(app, "Server", return_value=listener) as server:
                with contextlib.redirect_stdout(output), self.assertRaises(KeyboardInterrupt):
                    app.main(["0"])
            server.assert_called_once_with((app.HOST, 0), app.Handler)
            listener.server_close.assert_called_once_with()
            self.assertIn(":43123;", output.getvalue())
            self.assertTrue(Path(app.DB).is_file())


if __name__ == "__main__":
    unittest.main()
