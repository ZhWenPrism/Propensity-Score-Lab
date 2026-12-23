import os
from pathlib import Path
import subprocess
import sys
import unittest
from _support import APP

class StoreImportTest(unittest.TestCase):
    def test_storage_can_run_without_http_handlers_or_server_configuration(self):
        code="""
import importlib.abc,sys,tempfile,os
from contextlib import closing
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname in ("app","http.server","socketserver"):
            raise AssertionError("unexpected server import")
sys.meta_path.insert(0,Block())
import submission_store as store
with tempfile.TemporaryDirectory() as root:
    path=os.path.join(root,"saved.db")
    connect=lambda:store.connect(path)
    sub={"name":"Example","agency":"fda","answers":[{"id":"q1","layers":["evidence"],"reason":"Example"}],
         "decision":{},"primary":{}}
    assert store.save_submission(connect,"2026-01-01T00:00:00Z",sub)==1
    with store.export_file(connect) as output:
        assert output.read().startswith(bytes.fromhex("efbbbf"))
"""
        env=os.environ.copy()
        env["BRA_PORT"]="invalid"
        env["PYTHONPATH"]=str(APP.parent)
        result=subprocess.run([sys.executable,"-B","-c",code],env=env,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.assertEqual(result.returncode,0,result.stderr)
