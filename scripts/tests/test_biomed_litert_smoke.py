import hashlib
import tempfile
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from biomed_litert_smoke import check_asset, check_vector, format_text


class BiomedSmokeTests(unittest.TestCase):
    def test_query_and_document_prompts(self) -> None:
        self.assertEqual(format_text('query', '  phenotype  '),
                         'task: search result | query: phenotype')
        self.assertEqual(format_text('document', ' evidence ', ' Article '),
                         'title: Article | text: evidence')
        self.assertEqual(format_text('document', 'evidence'),
                         'title: none | text: evidence')
        self.assertEqual(format_text('similarity', 'feature'),
                         'task: sentence similarity | query: feature')

    def test_reject_bad_prompt_inputs(self) -> None:
        for role, text, title in [('invalid', 'a', ''), ('query', ' ', ''),
                                  ('query', 'a', 'title')]:
            with self.subTest(role=role, text=text, title=title):
                with self.assertRaises(ValueError):
                    format_text(role, text, title)

    def test_verified_asset_and_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            asset = Path(folder) / 'model.litertlm'
            asset.write_bytes(b'fixture')
            digest = hashlib.sha256(b'fixture').hexdigest()
            self.assertEqual(check_asset(asset, 7, digest), digest)
            for size, expected in [(8, digest), (7, 'a' * 64), (7, '')]:
                with self.subTest(size=size, expected=expected):
                    with self.assertRaises(ValueError):
                        check_asset(asset, size, expected)
            link = asset.with_name('link.litertlm')
            link.symlink_to(asset)
            with self.assertRaises(ValueError):
                check_asset(link, 7, digest)
            with self.assertRaises(ValueError):
                check_asset(asset.with_name('absent'), 7, digest)

    def test_vector_contract(self) -> None:
        for dimension in (256, 512, 768):
            self.assertEqual(check_vector([1.0] + [0.0] * (dimension - 1),
                                          dimension), 1.0)
        for values, dimension in [([1.0], 256), ([1.0] * 128, 128),
                                  ([0.0] * 256, 256), ([float('nan')] * 256, 256),
                                  ([float('inf')] * 256, 256), ([2.0] * 256, 256)]:
            with self.subTest(dimension=dimension):
                with self.assertRaises(ValueError):
                    check_vector(values, dimension)
