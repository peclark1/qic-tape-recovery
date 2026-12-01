#!/usr/bin/env python3
"""Compare read tails between two acquisitions of the same IBM cartridge."""
import argparse
from collections import Counter
from itertools import pairwise
import json
from pathlib import Path

from recovery_toolkit import END, ERR, digest, frames, label, require, validate
from sector_evidence import TailModel, assess_fragment, unique_anchors


def capture(path):
    """Read labelled bodies. Capture directories supply journals and gap evidence."""
    path = Path(path)
    info = validate(path) if path.is_dir() else None
    tape = path / "capture.tap" if info else path
    gaps = []
    if info:
        for line in (path / "capture.jsonl").read_text().splitlines():
            event = json.loads(line)
            if event["event"] == "possible_gap":
                gaps.append(event["offset"])
    files = {}
    header = volume = None
    file = 0
    for position, marker, payload in frames(tape):
        if marker == END:
            break
        if marker == 0:
            file += 1
        elif file % 3 == 0:
            entry = label(payload)
            if entry and not marker & ERR:
                if entry["type"] == "VOL1":
                    volume = entry["text"]
                elif entry["type"] == "HDR1":
                    header = entry["text"]
                    require(header not in files, "duplicate IBM label")
                    files[header] = []
        elif file % 3 == 1 and header:
            files[header].append((position, payload, bool(marker & ERR)))
        elif file % 3 == 2:
            header = None
    require(volume is not None, "missing clean IBM VOL1")
    return volume, files, gaps, info or {"image_sha256": digest(tape)}


def compare_runs(observed, reference, observed_gaps, reference_gaps, model):
    stats = Counter()
    if not any(flag for _, _, flag in observed):
        return stats
    pairs = unique_anchors(*[[data if not flag else None for _, data, flag in rows]
                             for rows in (observed, reference)])
    if pairs is None:
        stats["crossed_anchors"] += 1
        return stats
    stats["unique_anchors"] += len(pairs)
    for (a, b), (c, d) in pairwise(pairs):
        segment = observed[a+1:c]
        if not any(flag for _, _, flag in segment):
            continue
        clean = reference[b+1:d]
        if (any(flag for _, _, flag in clean) or
                any(observed[a][0] < p <= observed[c][0] for p in observed_gaps) or
                any(reference[b][0] < p <= reference[d][0] for p in reference_gaps)):
            stats["bracket_without_clean_reference"] += 1
            continue
        original = b"".join(data for _, data, _ in clean)
        if sum(len(data) for _, data, _ in segment) != len(original):
            stats["unequal_bracket"] += 1
            continue
        # Immediate anchors are exact and observed in both acquisitions.
        prefix, suffix = reference[b][1], reference[d][1]
        surrounding = prefix + original + suffix
        end = 0
        for _, data, flag in segment:
            start, end = end, end + len(data)
            if not flag:
                stats["unflagged_checked"] += 1
                stats["unflagged_wrong"] += data != original[start:end]
                continue
            at = len(prefix) + end + model.displacement
            begin = at - min(len(data), model.tail)
            shifted = surrounding[begin:at] if 0 <= begin < at <= len(surrounding) else None
            result = assess_fragment(data, original[start:end], shifted, model)
            stats["flagged_checked"] += 1
            stats["flagged_wrong"] += bool(result["changed"])
            stats["flagged_wrong_before_tail"] += bool(result["before_tail"])
            stats[result["signature"]] += 1
    return stats


def compare(primary, comparison, model):
    volume, files, gaps, info = capture(primary)
    other_volume, other_files, other_gaps, other_info = capture(comparison)
    require(volume == other_volume, "different IBM VOL1 labels")
    result = {}
    for key in files.keys() & other_files.keys():
        rows = files[key]
        if rows:
            result[key[4:21].strip()] = dict(compare_runs(rows, other_files[key], gaps, other_gaps, model))
    return dict(primary=info, comparison=other_info, files=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", help="capture directory or original TAP")
    parser.add_argument("comparison", help="a separate acquisition of the same cartridge")
    parser.add_argument("--tail", type=int, default=512)
    parser.add_argument("--displacement", type=int, default=1024)
    args = parser.parse_args()
    print(json.dumps(compare(args.primary, args.comparison, TailModel(args.tail, args.displacement)),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
