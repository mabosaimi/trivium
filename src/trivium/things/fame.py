import math
import statistics
from collections.abc import Sequence


def median_views(monthly: Sequence[int]) -> float:
    """The views of the middle month, so a month in the news does not count as fame."""
    return float(statistics.median(monthly))


def affinity(audience_share: float, global_share: float | None, clamp: float = 3.0) -> float:
    """How much more the audience reads a thing than the world does, in doublings, held to ±clamp."""
    if not global_share:
        return 0.0
    if audience_share <= 0:
        return -clamp
    return max(-clamp, min(clamp, math.log2(audience_share / global_share)))


def raw_fame(views: float, aff: float, home: bool, w_affinity: float = 0.25, w_home: float = 0.5) -> float:
    return math.log10(1 + views) + w_affinity * aff + w_home * home
