from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_recovery_toolkit import frame, mark, label, tape
from compare_capture_tails import compare, independence
from recovery_toolkit import END
from sector_evidence import TailModel


class CaptureComparisonTests(unittest.TestCase):
    def test_rejects_self_and_byte_identical_copies(self):
        with TemporaryDirectory() as directory:
            a, b = (Path(directory) / x for x in ("one.tap", "copy.tap"))
            for path in (a, b):
                path.write_bytes(tape(b"old"))
            for other in (a, b):
                with self.assertRaisesRegex(ValueError, "identical tape images"):
                    compare(a, other, TailModel(4, 4))
            with self.assertRaisesRegex(ValueError, "distinct validated journals"):
                compare(a, b, TailModel(4, 4), proven_identical=True)

    def test_identical_image_only_with_distinct_journals_and_attestation(self):
        a = dict(image_sha256="image", journal_sha256="first")
        b = dict(image_sha256="image", journal_sha256="second")
        with self.assertRaisesRegex(ValueError, "same acquisition journal"):
            independence(a, a.copy(), True)
        with self.assertRaisesRegex(ValueError, "identical tape images"):
            independence(a, b)
        self.assertIn("operator_attestation", independence(a, b, True))

    def test_repeated_identifiers_and_exact_headers_keep_distinct_ordinals(self):
        def file(sequence, content, flagged):
            header = label("HDR1")
            header = header[:31] + sequence.encode("cp037") + header[35:]
            return frame(header) + mark() + frame(b"left") + frame(content, flagged) + \
                frame(b"right") + mark() + frame(label("EOF1", 3)) + mark()

        def image(content, flagged):
            volume = frame("VOL1TEST01".ljust(80).encode("cp037"))
            return volume + file("0001", content, flagged) + file("0002", content, flagged) + \
                file("0002", content, flagged) + mark(END)

        with TemporaryDirectory() as directory:
            a, b = (Path(directory) / x for x in ("primary.tap", "reference.tap"))
            a.write_bytes(image(b"OLD!", True))
            b.write_bytes(image(b"NEW!", False))
            result = compare(a, b, TailModel(4, 4))
        self.assertEqual(result["acquisition_evidence"], "distinct_images_only")
        self.assertEqual([(f["ordinal"], f["header"]["file_sequence"]) for f in result["files"]],
                         [(1, "0001"), (2, "0002"), (3, "0002")])
        self.assertTrue(all(f["stats"]["flagged_wrong"] == 1 for f in result["files"]))
