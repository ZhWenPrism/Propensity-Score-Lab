from _support import ServerCase


class ExportKeyQueryTest(ServerCase):
    def test_duplicate_key_values_are_rejected_even_when_one_is_correct(self):
        for query in ("key=example-key&key=wrong", "key=example-key&key=example-key",
                      "key=&key=example-key"):
            with self.subTest(query=query):
                self.assertEqual(self.request("/api/submissions.csv?" + query)[0], 403)

    def test_one_valid_key_can_coexist_with_unrelated_query_fields(self):
        self.assertEqual(self.request("/api/submissions.csv?key=example-key&format=csv")[0], 200)

    def test_malformed_utf8_is_forbidden_without_dropping_the_connection(self):
        self.assertEqual(self.request("/api/submissions.csv?key=%FF")[0], 403)
