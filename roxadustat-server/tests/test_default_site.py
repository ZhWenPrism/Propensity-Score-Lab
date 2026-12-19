import os
from pathlib import Path
import unittest
from unittest.mock import patch

from _support import APP, load_server


class DefaultSiteTest(unittest.TestCase):
    def test_checkout_uses_the_homework_page_when_no_bundle_is_present(self):
        expected = APP.parents[1] / "roxadustat"
        with patch.dict(os.environ, {}, clear=False), patch.object(os.path, "isfile") as isfile:
            os.environ.pop("BRA_SITE_DIR", None)
            isfile.return_value = False
            module = load_server()
        self.assertEqual(Path(module.SITE_DIR), expected)
        self.assertTrue((expected / "index.html").is_file())

    def test_explicit_site_directory_still_takes_precedence(self):
        with patch.dict(os.environ, {"BRA_SITE_DIR": str(APP.parent / "custom-site")}):
            module = load_server()
        self.assertEqual(module.SITE_DIR, str(APP.parent / "custom-site"))

    def test_deployment_bundle_keeps_its_existing_default(self):
        with patch.dict(os.environ, {}, clear=False), patch.object(os.path, "isfile", return_value=True):
            os.environ.pop("BRA_SITE_DIR", None)
            module = load_server()
        self.assertEqual(Path(module.SITE_DIR), (APP.parent / ".." / "demo").resolve())
