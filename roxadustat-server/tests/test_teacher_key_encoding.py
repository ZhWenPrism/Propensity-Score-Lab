from pathlib import Path
from _support import ServerCase


class TeacherKeyEncodingTest(ServerCase):
    def test_bom_prefixed_utf8_keys_keep_the_same_credential(self):
        Path(self.app.KEY_FILE).write_bytes(b"\xef\xbb\xbfexample-key")
        self.assertEqual(self.app.teacher_key(), "example-key")
        self.assertEqual(self.request("/api/submissions.csv?key=example-key")[0], 200)

    def test_invalid_utf8_key_files_are_treated_as_missing_credentials(self):
        Path(self.app.KEY_FILE).write_bytes(b"\xffinvalid")
        try:
            key = self.app.teacher_key()
        except UnicodeError:
            self.fail("an unreadable key file must not abort the request")
        self.assertEqual(key, "")
        self.assertEqual(self.request("/api/submissions.csv?key=example-key")[0], 403)
