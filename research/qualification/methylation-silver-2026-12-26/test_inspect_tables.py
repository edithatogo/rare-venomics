"""Network-free checks for the bounded hosted shape probe."""

import gzip
import io
import json
import unittest
from unittest.mock import patch

import inspect_tables as inspect


class TestMatrixHeader(unittest.TestCase):
    def test_minimized_shape(self):
        body = (
            '"ID_REF"\t"PRIVATE_1.Beta"\t"PRIVATE_1.Detection Pval"\t'
            '"PRIVATE_2.Beta"\t"PRIVATE_2.Detection Pval"\n'
            "cg00000001\t0.512345\t0\tNA\t0.08\ncg00000002\t1\t0\t1\t0\n"
        )
        result = inspect.shape(gzip.compress(body.encode()))
        self.assertEqual(result["layout"], ["probe", "beta", "detection", "beta", "detection"])
        self.assertEqual(result["cells"], 5)
        self.assertEqual(result["columns"], 5)
        self.assertEqual(result["delimiter"], "tab")
        for sensitive in ["PRIVATE", "0.512345", "0.08", "cg0000", "ID_REF"]:
            self.assertNotIn(sensitive, json.dumps(result))

    def test_no_corner_and_truncated_gzip(self):
        raw = b"GSM00001,GSM00002\ncg12345678,0.45,NULL\ncg23456789,0.5,1\n"
        result = inspect.shape(gzip.compress(raw)[:-6])
        self.assertEqual(result["columns"], 2)
        self.assertEqual(result["cells"], 3)
        self.assertEqual(result["layout"], ["geo", "geo"])
        self.assertEqual(result["delimiter"], "comma")
        with self.assertRaises(ValueError):
            inspect.shape(gzip.compress(b"PRIVATE_HEADER\n"))
        with self.assertRaises(ValueError):
            inspect.shape(gzip.compress(b"PRIVATE_HEADER\nPRIVATE_ROW\n"))

    def test_bounded_range(self):
        for status, content, value in [
            (206, b"abc", "bytes 0-2/8"),
            (200, b"abc", "bytes 0-2/8"),
            (206, b"abcd", "bytes 0-2/8"),
            (206, b"ab", "bytes 0-2/8"),
            (206, b"abc", "bytes 1-3/8"),
        ]:
            response = io.BytesIO(content)
            response.status = status
            response.headers = {"Content-Range": value}
            with patch("urllib.request.urlopen", return_value=response) as opener:
                if status == 206 and value == "bytes 0-2/8" and content == b"abc":
                    self.assertEqual(inspect.prefix("https://example.org", 8, 3), b"abc")
                    self.assertEqual(opener.call_args.args[0].get_header("Range"), "bytes=0-2")
                else:
                    with self.assertRaises(ValueError):
                        inspect.prefix("https://example.org", 8, 3)
