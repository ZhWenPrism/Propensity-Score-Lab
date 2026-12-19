import copy
import unittest

from _support import load_server, payload


class ValidationOwnershipTest(unittest.TestCase):
    def test_validation_returns_independent_normalized_fields(self):
        source = payload()
        source["name"] = "  Example   Student "
        source["decision"] = {"ndd": "approve", "rm": ["label"], "reason": " first  reason "}
        original = copy.deepcopy(source)
        result = load_server().validate(source)
        self.assertEqual(source, original)
        self.assertEqual(result["name"], "Example Student")
        self.assertEqual(result["decision"]["reason"], "first reason")
        result["answers"][0]["layers"].append("method")
        result["decision"]["rm"].append("monitor")
        self.assertEqual(source, original)

    def test_invalid_answers_do_not_mutate_the_source(self):
        source = payload()
        source["answers"].append(copy.deepcopy(source["answers"][0]))
        original = copy.deepcopy(source)
        with self.assertRaises(ValueError):
            load_server().validate(source)
        self.assertEqual(source, original)
