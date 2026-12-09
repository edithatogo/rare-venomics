"""Known-answer tests for all five-field directory permutations."""

import struct
import unittest

from idat_directory_matrix import variants


class DirectoryMatrixTests(unittest.TestCase):
    def test_every_directory_order_preserves_original_payload_and_exact_fields(self):
        fields = [
            (1000, struct.pack("<i", 3)),
            (102, struct.pack("<3I", 11, 23, 41)),
            (103, struct.pack("<3H", 1, 256, 65535)),
            (104, struct.pack("<3H", 0, 32768, 65535)),
            (107, bytes([0, 3, 255])),
        ]
        offset = 66
        directory = []
        payload = b""
        for code, data in fields:
            directory.append(struct.pack("<Hq", code, offset))
            payload += data
            offset += len(data)
        raw = struct.pack("<4sqi", b"IDAT", 3, 5) + b"".join(directory) + payload
        observed = list(variants(raw))
        self.assertEqual(len(observed), 120)
        self.assertEqual(len({data for _, data in observed}), 120)
        self.assertEqual(len({name for name, _ in observed}), 120)
        for _, data in observed:
            self.assertEqual(data[:16], raw[:16])
            self.assertEqual(data[66:], raw[66:])
            self.assertEqual(sorted(data[i : i + 10] for i in range(16, 66, 10)), sorted(directory))
        self.assertEqual(observed[0], ("directory_000.idat", raw))
        self.assertEqual(observed[-1][1], raw[:16] + b"".join(reversed(directory)) + raw[66:])
        self.assertEqual(observed, list(variants(raw)))

    def test_scope_is_only_exact_five_field_fixture(self):
        for raw in (
            b"",
            b"IDAT" + b"\0" * 12,
            b"IDAT" + struct.pack("<qi", 3, 6) + b"\0" * 60,
            b"IDAT" + struct.pack("<qi", 3, 5) + b"\0" * 50,
        ):
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    list(variants(raw))
