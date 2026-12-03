import struct
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from scan_displaced_sectors import scan


def frame(data, error=False):
    marker = struct.pack("<I", len(data) | (0x80000000 if error else 0))
    return marker + data + (b"\0" if len(data) % 2 else b"") + marker


def label(kind, count=0):
    value = list(" " * 80)
    value[:4] = kind
    value[4:21] = "EXAMPLE".ljust(17)
    value[21:27] = "TEST01"
    value[27:35] = "00010001"
    value[54:60] = f"{count:06d}"
    return frame("".join(value).encode("cp037"))


def tape(records):
    mark = b"\0" * 4
    return (label("HDR1") + mark + b"".join(frame(data, error)
            for data, error in records) + mark + label("EOF1", len(records))
            + mark + b"\xff" * 4)


class ScanTests(unittest.TestCase):
    def run_scan(self, records):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.tap"
            original = tape(records)
            path.write_bytes(original)
            report = scan(path)
            self.assertEqual(path.read_bytes(), original)
            return report["files"][0]

    def test_cross_block_match_and_flag(self):
        a = bytes(range(256)) * 2
        b = bytes(reversed(range(256))) * 2
        report = self.run_scan([(a + b, True), (a, False)])
        self.assertEqual(len(report["hits"]), 1)
        hit = report["hits"][0]
        self.assertEqual(hit["target"]["block"], 1)
        self.assertEqual(hit["target"]["sector"], 0)
        self.assertTrue(hit["target"]["record_error_flag"])
        self.assertEqual(hit["displaced"]["block"], 2)
        self.assertEqual(hit["classification"], "unclassified-signature")
        self.assertTrue(report["declared_count_matches"])

    def test_low_diversity_excluded(self):
        report = self.run_scan([(bytes(1536), False)])
        self.assertFalse(report["hits"])
        self.assertEqual(report["low_diversity_skipped"], 1)

    def test_variable_record_coordinates(self):
        a = bytes(range(256)) * 2
        report = self.run_scan([(bytes(513), False),
                                (bytes(511) + a + bytes(512) + a, False)])
        self.assertEqual(report["cross_record_sectors_skipped"], 1)
        hit = report["hits"][0]
        self.assertEqual(hit["target"]["file_offset"], 1024)
        self.assertEqual(hit["target"]["stored_offset"], 511)
        self.assertIsNone(hit["target"]["sector"])

    def test_cluster_is_not_proof(self):
        a = bytes(range(256)) * 2
        b = bytes(reversed(range(256))) * 2
        report = self.run_scan([((a + b) * 3, False)])
        self.assertEqual(len(report["hits"]), 4)
        self.assertTrue(all(h["pattern"] == "clustered" and
                            h["classification"] == "unclassified-signature"
                            for h in report["hits"]))


if __name__ == "__main__":
    unittest.main()
