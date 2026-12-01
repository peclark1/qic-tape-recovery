import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from compare_capture_tails import compare_runs
from recovery_toolkit import sha
from sector_evidence import (
    TailModel, assess_fragment, donor_candidates, two_sided_matches, unique_anchors,
)


class SectorEvidenceTests(unittest.TestCase):
    def test_confirmed_tail_and_missing_truth(self):
        model = TailModel(4, 8)
        result = assess_fragment(b"abcXYYYY", b"abcdZZZZ", b"YYYY", model)
        self.assertEqual(result["signature"], "match-with-earlier-corruption")
        self.assertEqual(result["before_tail"], 1)
        self.assertEqual(assess_fragment(b"abcdYYYY", b"abcdZZZZ", b"YYYY", model)["signature"],
                         "corroborated")
        self.assertEqual(assess_fragment(b"abcdYYYY", b"abcdZZZZ", None, model)["signature"],
                         "unavailable")

    def test_repetition_is_not_corruption(self):
        result = assess_fragment(b"ABAB", b"ABAB", b"ABAB", TailModel(4, 8))
        self.assertEqual(result["changed"], 0)
        self.assertEqual(result["signature"], "repetition")

    def test_repeated_and_crossed_anchors(self):
        self.assertEqual(unique_anchors([b"a", b"b", b"a"], [b"b", b"a"]), [(1, 0)])
        self.assertIsNone(unique_anchors([b"a", b"b"], [b"b", b"a"]))

    def test_exhaustive_conflicts_within_one_donor(self):
        target = b"abcdWXYZefgh"
        donor = b"abcd1234efghabcd5678efgh"
        def good(start, end):
            return True
        def good_target(start, end):
            return start != 4
        result = donor_candidates(target, 4, good_target,
                                  [("other build", donor, good, [(0, 12), (12, 24)])],
                                  sector=4, min_diversity=4)
        self.assertEqual(set(result), {sha(b"1234"), sha(b"5678")})
        result = donor_candidates(target, 4, good_target, [("partial", donor, good, [(0, 8)])],
                                  sector=4, min_diversity=4)
        self.assertEqual(result, {})

    def test_comparison_requires_both_clean_anchors_and_no_journal_gap(self):
        reference = [(0, b"ABCD", False), (12, b"abcd1111QRST", False),
                     (32, b"WXYZ", False)]
        observed = [(0, b"ABCD", False), (12, b"abcdQRST", True),
                    (28, b"QRST", False), (40, b"WXYZ", False)]
        model = TailModel(4, 4)
        result = compare_runs(observed, reference, [], [], model)
        self.assertEqual(result["corroborated"], 1)
        self.assertEqual(result["unflagged_checked"], 1)
        blocked = compare_runs(observed, reference, [20], [], model)
        self.assertEqual(blocked["flagged_checked"], 0)
        self.assertEqual(blocked["bracket_without_clean_reference"], 1)

    def test_disk_offsets_exclude_headers_and_keep_every_copy(self):
        disk = b"HHabcdHH1234HHefgh" * 2
        self.assertEqual(list(two_sided_matches(disk, b"abcd", b"efgh",
                                              left=6, right=6, stride=6, data_offset=2)), [8, 26])


if __name__ == "__main__":
    unittest.main()
