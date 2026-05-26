"""Historical reference data for HK IPO allotment rate patterns.

Patterns are derived from HK IPO data 2022-2025.
Structure: {subscription_multiple_bin: {lots: (min_rate%, avg_rate%, max_rate%)}}
All rates are the percentage chance of winning at least 1 lot.
"""

HISTORICAL_ALLOTMENT_PATTERNS = {
    # subscription_multiple_range -> { representative_lots: (min, avg, max) }
    "0-1x": {
        1:  (90, 100, 100),
        5:  (85, 100, 100),
        10: (80, 100, 100),
        50: (50, 85,  100),
        100:(20, 60,  100),
        350:(10, 40,  80),
        400:(30, 70,  100),
        1000:(20, 60, 100),
    },
    "1-5x": {
        1:  (70, 85, 100),
        5:  (55, 75, 95),
        10: (35, 60, 90),
        50: (15, 38, 70),
        100:(5,  20, 45),
        350:(1,  5,  15),
        400:(5,  30, 60),
        1000:(3, 20, 50),
    },
    "5-15x": {
        1:  (35, 55, 80),
        5:  (20, 40, 65),
        10: (10, 28, 50),
        50: (3,  10, 28),
        100:(1,  5,  15),
        350:(0.3, 1.5, 5),
        400:(1,  8,  22),
        1000:(0.5, 5, 15),
    },
    "15-50x": {
        1:  (10, 25, 45),
        5:  (4,  12, 30),
        10: (1.5, 6,  18),
        50: (0.3, 1.5, 6),
        100:(0.1, 0.6, 3),
        350:(0.05, 0.2, 1),
        400:(0.2, 1.5, 5),
        1000:(0.1, 0.8, 3),
    },
    "50-100x": {
        1:  (2,  8,  20),
        5:  (0.8, 3.5, 10),
        10: (0.3, 2,  6),
        50: (0.1, 0.5, 2.5),
        100:(0.03, 0.2, 1),
        350:(0.01, 0.08, 0.4),
        400:(0.08, 0.6, 2),
        1000:(0.04, 0.3, 1.5),
    },
    "100-200x": {
        1:  (0.5, 3,  10),
        5:  (0.2, 1.5, 5),
        10: (0.08, 0.8, 3),
        50: (0.03, 0.2, 1.2),
        100:(0.01, 0.1, 0.6),
        350:(0.005, 0.04, 0.2),
        400:(0.04, 0.3, 1.2),
        1000:(0.02, 0.15, 0.8),
    },
    "200-500x": {
        1:  (0.1, 1,  5),
        5:  (0.05, 0.5, 2.5),
        10: (0.02, 0.3, 1.5),
        50: (0.01, 0.1, 0.6),
        100:(0.005, 0.05, 0.3),
        350:(0.003, 0.02, 0.1),
        400:(0.02, 0.15, 0.6),
        1000:(0.01, 0.08, 0.4),
    },
    "500x+": {
        1:  (0.05, 0.5, 3),
        5:  (0.02, 0.2, 1.5),
        10: (0.01, 0.12, 0.8),
        50: (0.005, 0.04, 0.3),
        100:(0.003, 0.02, 0.15),
        350:(0.002, 0.01, 0.08),
        400:(0.01, 0.08, 0.3),
        1000:(0.005, 0.04, 0.2),
    },
}


def get_bin_for_multiple(subscription_multiple: float) -> str:
    """Return the bin key for a given subscription multiple."""
    x = subscription_multiple
    if x < 1:
        return "0-1x"
    elif x < 5:
        return "1-5x"
    elif x < 15:
        return "5-15x"
    elif x < 50:
        return "15-50x"
    elif x < 100:
        return "50-100x"
    elif x < 200:
        return "100-200x"
    elif x < 500:
        return "200-500x"
    else:
        return "500x+"


def interpolate_for_lots(bin_key: str, lots: int) -> tuple:
    """Get (min, avg, max) allotment rates for a specific lots count in a bin.

    Uses linear interpolation between nearest known lot sizes on a log-log scale.
    """
    patterns = HISTORICAL_ALLOTMENT_PATTERNS[bin_key]
    known_lots = sorted(patterns.keys())

    # Find bracketing known lots
    if lots <= known_lots[0]:
        return patterns[known_lots[0]]
    if lots >= known_lots[-1]:
        return patterns[known_lots[-1]]

    for i in range(len(known_lots) - 1):
        lo, hi = known_lots[i], known_lots[i + 1]
        if lo <= lots <= hi:
            # Linear interpolation between lo and hi rates
            frac = (lots - lo) / (hi - lo)
            lo_rates = patterns[lo]
            hi_rates = patterns[hi]
            result = tuple(
                lo_r + frac * (hi_r - lo_r)
                for lo_r, hi_r in zip(lo_rates, hi_rates)
            )
            return result

    return patterns[known_lots[-1]]
