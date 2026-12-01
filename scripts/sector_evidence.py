"""Report-only primitives for drive characterization and two-sided donor search."""
from dataclasses import dataclass
from itertools import pairwise

from recovery_toolkit import require, sha


@dataclass(frozen=True)
class TailModel:
    tail: int = 512
    displacement: int = 1024

    def __post_init__(self):
        require(self.tail > 0 and self.displacement != 0, "invalid drive model")


def assess_fragment(observed, original, displaced, model):
    """Compare a placed read with independent original bytes, in stored coordinates."""
    require(len(observed) == len(original) and bool(original), "incomplete comparison")
    differences = [i for i, (a, b) in enumerate(zip(observed, original)) if a != b]
    width = min(model.tail, len(observed))
    tail = observed[-width:]
    require(displaced is None or len(displaced) == width, "incomplete displaced window")
    if displaced is None:
        signature = "unavailable"
    elif displaced != tail:
        signature = "different"
    elif displaced == original[-width:]:
        signature = "repetition"
    elif differences and differences[0] < len(observed) - width:
        signature = "match-with-earlier-corruption"
    else:
        signature = "corroborated"
    return dict(changed=len(differences),
                before_tail=sum(i < len(observed) - width for i in differences),
                first_changed=differences[0] if differences else None,
                last_changed=differences[-1] if differences else None,
                signature=signature)


def unique_anchors(reference, observed):
    """Pair unique exact complete payloads. None denotes ineligible records.

    Return None on crossed anchors because file order is then unresolved.
    """
    indexes = []
    for stream in (reference, observed):
        hits = {}
        for i, data in enumerate(stream):
            if data is not None:
                digest = sha(data)
                hits[digest] = i if digest not in hits else None
        indexes.append(hits)
    left, right = indexes
    pairs = [(i, right[key]) for key, i in left.items()
             if i is not None and right.get(key) is not None and reference[i] == observed[right[key]]]
    if any(j >= k for (_, j), (_, k) in pairwise(pairs)):
        return None
    return pairs


def two_sided_matches(data, before, after, *, left, right, stride, data_offset=0):
    """Yield all aligned centers between exact flanks at fixed byte distances.

    An empty or partial center is excluded. Callers decide whether the center
    and flanks have independent provenance and lie inside the intended object.
    """
    require(len(before) == len(after) > 0 and stride > 0 and
            0 <= data_offset < stride and data_offset + len(before) <= stride and left >= len(before) and right >= len(after),
            "invalid context geometry")
    anchor = data.find(before)
    while anchor >= 0:
        center = anchor + left
        end = center + right + len(after)
        if anchor % stride == data_offset and end <= len(data) and \
                data[center + right:end] == after:
            yield center
        anchor = data.find(before, anchor + 1)


def donor_candidates(target, offset, verified, donors, *, sector=512, radius=3,
                     object_bounds=None, min_diversity=9, max_flanks=None):
    """Group eligible offsets by center digest and retain conflicting values.

    verified(start, end) and each donor's coverage callback admit only
    independently supported bytes. Optional object bounds constrain context.
    Each donor is (name, bytes, coverage callback, allowed intervals). Use
    max_flanks to limit the search to that many eligible pages on each side.
    """
    require(sector > 0 and radius > 0 and min_diversity > 0 and
            offset % sector == 0 and 0 <= offset <= len(target) - sector, "invalid target")
    require(max_flanks is None or max_flanks > 0, "invalid flank limit")
    lower, upper = object_bounds or (0, len(target))
    require(0 <= lower <= offset and offset + sector <= upper <= len(target),
            "invalid target object bounds")
    def flanks(direction):
        found = []
        for step in range(1, radius + 1):
            start = offset + direction * step * sector
            end = start + sector
            if lower <= start and end <= upper and verified(start, end):
                data = target[start:end]
                if len(set(data)) >= min_diversity:
                    found.append((step, data))
                    if len(found) == max_flanks:
                        break
        return found

    result = {}
    for lstep, before in flanks(-1):
        for rstep, after in flanks(1):
            left, right = sector * lstep, sector * rstep
            for name, data, covered, intervals in donors:
                for center in two_sided_matches(data, before, after, left=left,
                                                right=right, stride=sector):
                    if not any(lo <= center - left and center + right + sector <= hi
                               for lo, hi in intervals):
                        continue
                    if all(covered(p, p + sector) for p in (center - left, center, center + right)):
                        digest = sha(data[center:center + sector])
                        result.setdefault(digest, set()).add((name, center, lstep, rstep))
    return {digest: sorted(hits) for digest, hits in sorted(result.items())}
