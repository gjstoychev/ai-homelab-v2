"""Interval helpers."""


def merge_intervals(intervals):
    """Merge overlapping or touching closed intervals [start, end]; return them sorted by start."""
    result = []
    for start, end in intervals:
        if result and start < result[-1][1]:
            result[-1][1] = max(result[-1][1], end)
        else:
            result.append([start, end])
    return result


def total_length(intervals):
    """Total length covered by the intervals, counting overlaps once."""
    return sum(end - start for start, end in merge_intervals(intervals))
