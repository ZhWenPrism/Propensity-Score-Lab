import json
from urllib.error import HTTPError
from urllib.request import Request
from _support import ServerCase, payload


class DuplicateJSONFieldsTest(ServerCase):
    def post_raw(self, body):
        request = Request(self.base + "/api/submit", data=body.encode("utf-8"),
                          headers={"Content-Type": "application/json"})
        try:
            with self.client.open(request, timeout=3) as response:
                return response.status
        except HTTPError as error:
            return error.code

    def test_repeated_top_level_and_nested_fields_cannot_replace_answers(self):
        body = json.dumps(payload())
        examples = [body.replace('"name": "Example"', '"name": "Earlier", "name": "Example"'),
                    body.replace('"id": "q1"', '"id": "q0", "id": "q1"'),
                    body.replace('"reason": "Example"', '"reason": "Earlier", "reason": "Example"')]
        for raw in examples:
            with self.subTest(body=raw):
                self.assertEqual(self.post_raw(raw), 400)

    def test_unique_fields_keep_the_existing_submission_contract(self):
        self.assertEqual(self.post_raw(json.dumps(payload())), 200)
