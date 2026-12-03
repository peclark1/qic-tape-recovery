#!/usr/bin/env python3
"""Report possible displaced copies in the stored bytes of labelled SIMH files.

A signature is NOT proof of damage. In particular, repeating tables and
blank sectors can be authentic. Coordinates refer to stored tape bytes,
not decompressed save blocks. No tape bytes are changed.
"""
import argparse
from collections import deque
import json
from pathlib import Path

from recovery_toolkit import digest, frames, inventory, key, require, sha


def scan(path, *, width=512, displacement=1024, min_distinct=9):
    require(width > 0 and displacement >= width and displacement % width == 0,
            "displacement must be a positive whole number of sectors")
    require(1 <= min_distinct <= min(256, width), "invalid diversity threshold")
    before = digest(path)
    files = inventory(path)
    # Use validated frame offsets, not assumptions about block length or labels.
    positions = {record["offset"]: (i, block, record)
                 for i, f in enumerate(files)
                 for block, record in enumerate(f["records"], 1)}
    reports = [dict(identity=key(f), declared_count_matches=f["count_matches"],
                    label_identity_matches=f["identity_matches"], hits=[],
                    sectors_tested=0, low_diversity_skipped=0,
                    cross_record_sectors_skipped=0, complete_sectors=0, stored_bytes=0) for f in files]
    pending = deque()
    active = None
    file_offset = 0
    lag = displacement // width
    for offset, marker, payload in frames(path):
        if offset not in positions:
            continue
        i, block, record = positions[offset]
        if active != i:
            pending.clear()
            active, file_offset = i, 0
        # Logical sector alignment is relative to file start. A sector split
        # across records is deliberately excluded rather than mislabelled.
        start = (-file_offset) % width
        for local in range(start, len(payload) - width + 1, width):
            reports[i]["complete_sectors"] += 1
            data = payload[local:local + width]
            logical = file_offset + local
            coordinate = dict(block=block, stored_offset=local,
                              sector=local // width if local % width == 0 else None,
                              file_offset=logical, tap_payload_offset=offset + 4 + local,
                              record_error_flag=record["suspect"], sha256=sha(data))
            while pending and logical - pending[0][0]["file_offset"] >= displacement:
                old, candidate = pending.popleft()
                if logical - old["file_offset"] != displacement:
                    continue
                reports[i]["sectors_tested"] += 1
                diversity = len(set(candidate))
                if diversity < min_distinct:
                    reports[i]["low_diversity_skipped"] += 1
                    continue
                if candidate == data:
                    reports[i]["hits"].append(dict(target=old, displaced=coordinate,
                                                   distinct_bytes=diversity,
                                                   classification="unclassified-signature"))
            pending.append((coordinate, data))
            # The queue contains only the recent displacement-sized window.
            while len(pending) > lag + 1:
                pending.popleft()
        file_offset += len(payload)
        reports[i]["stored_bytes"] = file_offset
    for report in reports:
        report["cross_record_sectors_skipped"] = (report["stored_bytes"] // width
                                                   - report["complete_sectors"])
        # Consecutive signature hits at the same displacement are clues to
        # genuine periodic data, not automatic exoneration.
        runs = []
        for hit in report["hits"]:
            pos = hit["target"]["file_offset"]
            if runs and pos - runs[-1][-1]["target"]["file_offset"] <= displacement:
                runs[-1].append(hit)
            else:
                runs.append([hit])
        for run in runs:
            for hit in run:
                hit["nearby_signature_count"] = len(run)
                hit["pattern"] = "clustered" if len(run) > 1 else "isolated"
    require(before == digest(path), "input changed during scan")
    return dict(schema_version=1, image_sha256=before, sector_bytes=width,
                displacement_bytes=displacement, min_distinct=min_distinct,
                coordinates="one-based data blocks; zero-based stored byte offsets and sectors",
                warning="Signature candidates only; no claim of corruption or recovery. "
                        "Cross-record sectors and unlabelled regions are not tested.",
                files=reports, total_hits=sum(len(f["hits"]) for f in reports))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--sector-bytes", type=int, default=512)
    parser.add_argument("--displacement", type=int, default=1024)
    parser.add_argument("--min-distinct", type=int, default=9)
    args = parser.parse_args()
    print(json.dumps(scan(args.image, width=args.sector_bytes,
                          displacement=args.displacement, min_distinct=args.min_distinct), indent=2))


if __name__ == "__main__":
    main()
