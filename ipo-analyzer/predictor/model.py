"""HK IPO allotment rate prediction model."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

from .tiers import compute_tiers, SubscriptionTier
from .historical import get_bin_for_multiple, interpolate_for_lots


@dataclass
class TierPrediction:
    tier: SubscriptionTier
    win_rate_pct: float          # % chance of winning at least 1 lot
    win_rate_min: float          # pessimistic
    win_rate_max: float          # optimistic
    predicted_lots: float        # expected number of lots won
    expected_cost_hkd: float     # total subscription cost
    recommendation: str          # "稳中", "大概率中", "有机会", "抽奖"


@dataclass
class AllotmentPrediction:
    stock_code: str
    stock_name_cn: str
    subscription_multiple: float
    predicted_date: str
    tiers: List[TierPrediction]
    notes: List[str] = field(default_factory=list)


class AllotmentPredictor:
    """Predict HK IPO allotment rates based on subscription multiples."""

    def predict(
        self,
        stock_code: str,
        stock_name_cn: str,
        lot_size: int,
        offer_price_high: float,
        subscription_multiple: float,
        total_shares_offered: Optional[int] = None,
    ) -> AllotmentPrediction:
        """Generate allotment predictions for all standard tiers."""
        tiers = compute_tiers(lot_size, offer_price_high)
        bin_key = get_bin_for_multiple(subscription_multiple)

        # Clawback ratio: % of total offer allocated to retail tranche
        clawback = self._get_clawback_ratio(subscription_multiple)

        # Estimate number of retail applicants
        # Base: typical small IPO gets ~5k-15k retail applicants
        # Scales sub-linearly with subscription multiple
        estimated_applicants = self._estimate_applicants(
            subscription_multiple, lot_size, offer_price_high
        )

        predictions = []
        notes = []

        notes.append(f"零售回拨比例: {clawback * 100:.0f}%")
        notes.append(f"估算零售申请人数: ~{estimated_applicants:,}")

        for tier in tiers:
            min_rate, avg_rate, max_rate = interpolate_for_lots(bin_key, tier.lots)

            predicted_lots = tier.lots * (avg_rate / 100)
            cost = tier.lots * lot_size * offer_price_high

            if avg_rate >= 80:
                rec = "稳中"
            elif avg_rate >= 30:
                rec = "大概率中"
            elif avg_rate >= 5:
                rec = "有机会"
            elif avg_rate >= 1:
                rec = "博一下"
            else:
                rec = "抽奖"

            predictions.append(TierPrediction(
                tier=tier,
                win_rate_pct=round(avg_rate, 2),
                win_rate_min=round(min_rate, 2),
                win_rate_max=round(max_rate, 2),
                predicted_lots=round(predicted_lots, 2),
                expected_cost_hkd=cost,
                recommendation=rec,
            ))

        return AllotmentPrediction(
            stock_code=stock_code,
            stock_name_cn=stock_name_cn,
            subscription_multiple=subscription_multiple,
            predicted_date=datetime.now().isoformat(timespec="minutes"),
            tiers=predictions,
            notes=notes,
        )

    def _get_clawback_ratio(self, subscription_multiple: float) -> float:
        """Determine retail tranche clawback ratio based on subscription multiple."""
        x = subscription_multiple
        if x < 15:
            return 0.10
        elif x < 50:
            return 0.20
        elif x < 100:
            return 0.30
        else:
            return 0.50

    def _estimate_applicants(
        self,
        subscription_multiple: float,
        lot_size: int,
        offer_price_high: float,
    ) -> int:
        """Estimate number of retail applicants.

        Base model: ~8000 baseline for a typical IPO
        Scales with subscription_multiple^0.6 (diminishing returns:
        hot IPOs attract more applicants, but not linearly).
        Adjusted by entry barrier (higher entry = fewer applicants).
        """
        entry_cost = lot_size * offer_price_high  # cost for 1 lot

        # Baseline applicants varies with entry cost
        if entry_cost < 3000:
            base = 15000  # low barrier, lots of retail
        elif entry_cost < 6000:
            base = 10000
        elif entry_cost < 10000:
            base = 7000
        elif entry_cost < 20000:
            base = 4000
        else:
            base = 2000

        # Scale with subscription multiple
        scaled = base * (subscription_multiple ** 0.6) if subscription_multiple > 0 else base

        # Floor and cap
        return max(500, min(int(scaled), 500_000))
