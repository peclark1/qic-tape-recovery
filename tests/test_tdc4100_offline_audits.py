"""Exercise offline firmware audit primitives with invented data."""
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from audit_tdc4100_0801 import validate_image
from audit_tdc4100_checksum import startup_sum
from audit_tdc4100_controller_crc import crc_msb


class OfflineFirmwareAuditTests(unittest.TestCase):
    def test_startup_checksum_uses_selected_windows(self):
        image = bytearray(131076)
        for offset, value in ((0x0A04, 2), (0x19FF, 3), (0x3A00, 5),
                              (0x10400, 7), (0x1F3FF, 11), (0x0A00, 13),
                              (0x1A00, 17), (0x1F400, 19), (0x20003, 23)):
            image[offset] = value
        self.assertEqual(startup_sum(image), 28)
        with self.assertRaisesRegex(ValueError, "image size"):
            startup_sum(image[:-1])

    def test_image_verifier_rejects_foreign_image(self):
        with self.assertRaisesRegex(ValueError, "size/hash mismatch"):
            validate_image(bytes(131076))

    def test_crc_matches_standard_synthetic_check_vector(self):
        self.assertEqual(crc_msb(b"123456789", 16, 0x1021), 0x29B1)
        self.assertEqual(crc_msb(b"", 32, 0x140A0445, 0x12345678), 0x12345678)
