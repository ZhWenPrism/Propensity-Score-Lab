import os
import subprocess
import sys
import unittest
from _support import APP

class StaticImportTest(unittest.TestCase):
    def test_static_policy_has_no_dependency_on_the_server_or_submission_database(self):
        code="""
import importlib.abc,sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname in ("app","http.server","sqlite3","submission_store"):
            raise AssertionError("unexpected server import")
sys.meta_path.insert(0,Block())
from static_files import site_path
assert site_path("/space%20name.js?version=1","root").endswith("space name.js")
"""
        env=os.environ.copy()
        env["BRA_PORT"]="invalid"
        env["PYTHONPATH"]=str(APP.parent)
        result=subprocess.run([sys.executable,"-B","-c",code],env=env,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.assertEqual(result.returncode,0,result.stderr)
