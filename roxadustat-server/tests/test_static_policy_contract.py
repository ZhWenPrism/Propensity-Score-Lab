from pathlib import Path
from _support import ServerCase

class StaticPolicyContractTest(ServerCase):
    def test_encoded_public_names_and_queries_still_resolve_with_get_and_head(self):
        (Path(self.app.SITE_DIR)/"space name.js").write_text("public asset",encoding="utf-8")
        for method in ("GET","HEAD"):
            status,body=self.request("/space%20name.js?version=1",method=method)
            self.assertEqual(status,200)
            self.assertEqual(body,b"public asset" if method=="GET" else b"")

    def test_hidden_parent_and_outside_files_remain_inaccessible(self):
        root=Path(self.app.SITE_DIR)
        (root/".hidden").mkdir()
        (root/".hidden"/"asset.txt").write_text("hidden",encoding="utf-8")
        for target in (root/".hidden"/"asset.txt",root.parent/"secret.txt"):
            with self.subTest(target=str(target)):
                with self.assertRaises(ValueError):
                    self.app.checked_static_path(str(target))
