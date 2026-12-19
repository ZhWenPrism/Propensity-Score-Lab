from pathlib import Path

from _support import ServerCase


class StaticVisibilityTest(ServerCase):
    def test_hidden_files_and_directory_listings_are_not_public(self):
        root = Path(self.app.SITE_DIR)
        (root / ".git").mkdir()
        (root / ".git" / "config").write_text("private fixture")
        (root / ".env").write_text("PRIVATE=fixture")
        (root / "files").mkdir()
        (root / "files" / "visible.txt").write_text("public fixture")
        for path in ("/.git/config", "/.env", "/files/"):
            with self.subTest(path=path):
                status, body = self.request(path)
                self.assertEqual(status, 404)
                self.assertNotIn(b"private fixture", body)
        self.assertEqual(self.request("/files/visible.txt"), (200, b"public fixture"))

    def test_public_assets_can_live_on_another_windows_drive(self):
        from unittest.mock import patch
        import os
        target = Path(self.app.SITE_DIR) / "image.txt"
        target.write_text("public")
        real_commonpath = os.path.commonpath
        def different_drive(paths):
            if paths[0] == os.path.realpath(self.app.HERE):
                raise ValueError("Paths are on different drives")
            return real_commonpath(paths)
        with patch.object(os.path, "commonpath", side_effect=different_drive):
            self.assertEqual(self.app.checked_static_path(str(target)), str(target.resolve()))
