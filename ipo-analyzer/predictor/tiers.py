"""Subscription tier definitions for HK IPO allotment prediction."""

from dataclasses import dataclass
from typing import List


@dataclass
class SubscriptionTier:
    tier_id: str           # "1手", "5手", "甲组尾", "乙组头"
    lots: int              # number of lots
    group: str             # "甲组" or "乙组"
    description: str       # human-readable


# Standard tier definitions relative to lot_size and offer_price
TIER_TEMPLATES = [
    # (id_prefix, lots, description_pattern)
    (1,   "1手"),
    (2,   "2手"),
    (3,   "3手"),
    (5,   "5手"),
    (10,  "10手"),
    (20,  "20手"),
    (30,  "30手"),
    (50,  "50手"),
    (100, "100手"),
    (200, "200手"),
    (350, "甲组尾"),
    (400, "乙组头"),
    (600, "乙组600手"),
    (1000, "乙组1000手"),
    (2000, "乙组2000手"),
]


def compute_tiers(
    lot_size: int,
    offer_price_high: float,
) -> List[SubscriptionTier]:
    """Generate standard tiers for an IPO based on lot size and price."""
    tiers = []
    boundary_hkd = 5_000_000  # 甲组/乙组 boundary

    for lots, desc in TIER_TEMPLATES:
        total_shares = lots * lot_size
        total_hkd = total_shares * offer_price_high

        if total_hkd < boundary_hkd:
            group = "甲组"
        else:
            group = "乙组"

        if desc == "甲组尾" and total_hkd >= boundary_hkd:
            # Adjust lots to be just under the boundary
            adjusted_lots = int(boundary_hkd / (lot_size * offer_price_high))
            if adjusted_lots > 0:
                lots = adjusted_lots
                total_hkd = lots * lot_size * offer_price_high
                group = "甲组"

        if desc == "乙组头" and total_hkd < boundary_hkd:
            lots = int(boundary_hkd / (lot_size * offer_price_high)) + 1

        tiers.append(SubscriptionTier(
            tier_id=f"{lots}手" if desc not in ("甲组尾", "乙组头") else desc,
            lots=lots,
            group=group,
            description=f"HKD {total_hkd:,.0f}",
        ))

    return tiers
