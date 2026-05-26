"""IPO scoring engine — aggregates factor scores into a 0-100 total."""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Callable, Any
from . import factors


WEIGHTS = [
    ("industry_sector",         0.15, "行业赛道"),
    ("financial_performance",   0.18, "财务表现"),
    ("valuation",               0.15, "估值水平"),
    ("underwriter_quality",     0.12, "保荐人声誉"),
    ("cornerstone_investors",   0.10, "基石投资者"),
    ("market_sentiment",        0.12, "市场情绪"),
    ("subscription_momentum",   0.10, "认购倍数动能"),
    ("use_of_proceeds",         0.08, "资金用途"),
]


@dataclass
class FactorScore:
    factor_key: str
    factor_name_cn: str
    raw_score: float
    weight: float
    weighted_score: float
    explanation: str


@dataclass
class ScoreResult:
    total_score: float
    recommendation: str
    recommendation_label: str
    factor_scores: List[FactorScore]
    missing_factors: List[str]
    warnings: List[str]

    @staticmethod
    def _get_recommendation(score: float) -> tuple:
        if score >= 80:
            return ("strong_buy", "强烈推荐认购", "#2ea043")
        elif score >= 65:
            return ("recommend", "推荐认购", "#7cb342")
        elif score >= 50:
            return ("neutral", "选择性认购", "#d29922")
        elif score >= 30:
            return ("avoid", "不建议认购", "#e8714b")
        else:
            return ("strong_avoid", "回避", "#da3633")


class IpoScorer:
    """Multi-factor IPO scoring engine."""

    def __init__(self, weights: List[tuple] = None):
        self.weights = weights or WEIGHTS

    def score(self, ipo_data: dict) -> ScoreResult:
        """Compute full score for an IPO. ipo_data is a dict with all available fields."""
        factor_scores = []
        missing = []
        warnings = []
        available_weight = 0.0

        # Map factor keys to their scoring functions
        factor_registry = {
            "industry_sector":          self._score_industry,
            "financial_performance":    self._score_financial,
            "valuation":                self._score_valuation,
            "underwriter_quality":      self._score_underwriter,
            "cornerstone_investors":    self._score_cornerstone,
            "market_sentiment":         self._score_sentiment,
            "subscription_momentum":    self._score_momentum,
            "use_of_proceeds":          self._score_proceeds,
        }

        for key, weight, name_cn in self.weights:
            scorer_fn = factor_registry.get(key)
            raw_score, explanation = scorer_fn(ipo_data)

            if raw_score is None:
                missing.append(name_cn)
                continue

            available_weight += weight
            factor_scores.append(FactorScore(
                factor_key=key,
                factor_name_cn=name_cn,
                raw_score=raw_score,
                weight=weight,
                weighted_score=0,  # filled below
                explanation=explanation,
            ))

        # Re-normalize weights if some factors are missing
        if available_weight == 0:
            return ScoreResult(
                total_score=50,
                recommendation="neutral",
                recommendation_label="数据不足，无法评分",
                factor_scores=[],
                missing_factors=[name for _, _, name in self.weights],
                warnings=["所有评分因子均无数据"],
            )

        total = 0.0
        for fs in factor_scores:
            normalized_weight = fs.weight / available_weight
            fs.weighted_score = fs.raw_score * normalized_weight
            total += fs.weighted_score
            fs.weight = normalized_weight  # store normalized weight for display

        if missing:
            warnings.append(f"以下因子无数据，已跳过并重新分配权重: {', '.join(missing)}")

        rec_key, rec_label, _ = ScoreResult._get_recommendation(total)
        return ScoreResult(
            total_score=round(total, 1),
            recommendation=rec_key,
            recommendation_label=rec_label,
            factor_scores=factor_scores,
            missing_factors=missing,
            warnings=warnings,
        )

    def _score_industry(self, data: dict) -> tuple:
        sector = data.get("industry_sector", "")
        if not sector:
            return None, "无行业信息"
        return factors.score_industry_sector(sector)

    def _score_financial(self, data: dict) -> tuple:
        revenue = data.get("revenue_history", [])
        profit = data.get("net_profit_history", [])
        cagr = data.get("revenue_cagr")
        if not revenue and not profit:
            return None, "无财务数据"
        return factors.score_financial_performance(revenue, profit, cagr)

    def _score_valuation(self, data: dict) -> tuple:
        pe_low = data.get("pe_ratio_low")
        pe_high = data.get("pe_ratio_high")
        sector = data.get("industry_sector", "")
        mkt_cap_low = data.get("market_cap_low")
        mkt_cap_high = data.get("market_cap_high")
        mid_cap = None
        if mkt_cap_low and mkt_cap_high:
            mid_cap = (mkt_cap_low + mkt_cap_high) / 2
        if pe_low is None and pe_high is None:
            return factors.score_valuation(None, None, sector, mid_cap)
        return factors.score_valuation(pe_low, pe_high, sector, mid_cap)

    def _score_underwriter(self, data: dict) -> tuple:
        uws = data.get("underwriters", [])
        if isinstance(uws, str):
            uws = [u.strip() for u in uws.split(",") if u.strip()]
        return factors.score_underwriter_quality(uws)

    def _score_cornerstone(self, data: dict) -> tuple:
        cs = data.get("cornerstones", [])
        return factors.score_cornerstone_investors(cs)

    def _score_sentiment(self, data: dict) -> tuple:
        recent = data.get("recent_ipo_returns")
        hsi = data.get("hsi_change_1m")
        return factors.score_market_sentiment(recent, hsi)

    def _score_momentum(self, data: dict) -> tuple:
        mult = data.get("subscription_multiple", 0)
        if mult is None:
            return None, "无认购倍数数据"
        return factors.score_subscription_momentum(mult)

    def _score_proceeds(self, data: dict) -> tuple:
        text = data.get("use_of_proceeds", "")
        return factors.score_use_of_proceeds(text)
