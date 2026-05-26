"""Individual factor scoring functions. Each returns a 0-100 sub-score."""

from typing import List, Optional, Dict, Tuple
from .constants import (
    SECTOR_TIERS, SECTOR_SCORES,
    UNDERWRITER_TIERS, UNDERWRITER_TIER_SCORES,
    CORNERSTONE_TIERS, CORNERSTONE_TIER_SCORES,
    INDUSTRY_PE_BENCHMARKS, DEFAULT_PE_BENCHMARK,
    PROCEEDS_POSITIVE_KEYWORDS, PROCEEDS_NEGATIVE_KEYWORDS,
)


def score_industry_sector(sector: str) -> Tuple[float, str]:
    """Score industry sector attractiveness, returns (score, explanation)."""
    sector_lower = sector.lower().strip()

    # Check for keyword match against known sectors
    best_tier = 5
    matched_key = ""
    for key, tier in SECTOR_TIERS.items():
        if key in sector_lower or sector_lower in key:
            if tier < best_tier:
                best_tier = tier
                matched_key = key

    lo, hi = SECTOR_SCORES.get(best_tier, (0, 24))
    # Score within tier range based on how trendy the sector currently is
    base_score = (lo + hi) / 2

    tier_names = {1: "热门赛道", 2: "较好赛道", 3: "中性赛道", 4: "冷门赛道", 5: "回避赛道"}
    explanation = f"行业「{sector}」属于{tier_names[best_tier]}"
    if matched_key:
        explanation += f"（匹配: {matched_key}）"
    explanation += f" — 基础分 {base_score:.0f}"

    return base_score, explanation


def score_financial_performance(
    revenue_values: List[float],
    profit_values: List[float],
    revenue_cagr: Optional[float] = None,
) -> Tuple[float, str]:
    """Score financial performance based on revenue growth and profitability."""
    parts = []

    # 1. Revenue CAGR (40%)
    if revenue_cagr is not None:
        cagr = revenue_cagr
    elif len(revenue_values) >= 2:
        cagr_val = (revenue_values[-1] / revenue_values[0]) ** (1 / (len(revenue_values) - 1)) - 1
        cagr = cagr_val * 100
    else:
        cagr = 0

    if cagr > 50:
        cagr_score = 95
        cagr_label = f"高速增长 ({cagr:.0f}%)"
    elif cagr > 30:
        cagr_score = 85
        cagr_label = f"快速增长 ({cagr:.0f}%)"
    elif cagr > 15:
        cagr_score = 65
        cagr_label = f"稳定增长 ({cagr:.0f}%)"
    elif cagr > 0:
        cagr_score = 45
        cagr_label = f"缓慢增长 ({cagr:.0f}%)"
    else:
        cagr_score = 15
        cagr_label = f"负增长 ({cagr:.0f}%)"
    parts.append(f"营收CAGR: {cagr_label}")

    # 2. Profitability trend (40%)
    if len(profit_values) >= 2:
        recent = profit_values[-1]
        earlier = profit_values[-2] if len(profit_values) >= 2 else profit_values[0]
        if recent > 0 and recent > earlier:
            profit_score = 95
            profit_label = "盈利且增长"
        elif recent > 0 and recent <= earlier:
            profit_score = 55
            profit_label = "盈利但下滑"
        elif recent <= 0 and recent > earlier:
            profit_score = 50
            profit_label = "亏损收窄"
        elif recent <= 0 and recent <= earlier:
            profit_score = 15
            profit_label = "亏损扩大"
        else:
            profit_score = 30
            profit_label = "数据不足"
    else:
        profit_score = 40
        profit_label = "无盈利数据"
    parts.append(f"盈利趋势: {profit_label}")

    # 3. Revenue scale (20%)
    if revenue_values:
        latest_rev = revenue_values[-1]
        if latest_rev > 10_000_000_000:
            scale_score = 90
            scale_label = f"大型 ({latest_rev / 1e9:.1f}B)"
        elif latest_rev > 1_000_000_000:
            scale_score = 70
            scale_label = f"中型 ({latest_rev / 1e9:.1f}B)"
        elif latest_rev > 100_000_000:
            scale_score = 50
            scale_label = f"小型 ({latest_rev / 1e6:.0f}M)"
        else:
            scale_score = 25
            scale_label = f"微型 ({latest_rev / 1e6:.0f}M)"
    else:
        scale_score = 40
        scale_label = "未知规模"
    parts.append(f"营收规模: {scale_label}")

    total = cagr_score * 0.4 + profit_score * 0.4 + scale_score * 0.2
    explanation = "；".join(parts)
    return total, explanation


def score_valuation(
    pe_low: Optional[float],
    pe_high: Optional[float],
    industry_sector: str,
    market_cap_mid: Optional[float] = None,
) -> Tuple[float, str]:
    """Score valuation by comparing P/E against industry benchmarks."""
    sector_lower = industry_sector.lower().strip()
    benchmark_pe = DEFAULT_PE_BENCHMARK
    for key, pe in INDUSTRY_PE_BENCHMARKS.items():
        if key in sector_lower or sector_lower in key:
            benchmark_pe = pe
            break

    if pe_high is not None and pe_high > 0:
        pe_val = (pe_low + pe_high) / 2 if pe_low is not None else pe_high
        ratio = pe_val / benchmark_pe

        if ratio < 0.7:
            val_score = 92
            label = f"显著低估 (PE {pe_val:.1f} vs 行业 {benchmark_pe:.0f})"
        elif ratio < 1.0:
            val_score = 78
            label = f"合理偏低 (PE {pe_val:.1f} vs 行业 {benchmark_pe:.0f})"
        elif ratio < 1.3:
            val_score = 60
            label = f"合理偏高 (PE {pe_val:.1f} vs 行业 {benchmark_pe:.0f})"
        elif ratio < 2.0:
            val_score = 35
            label = f"偏贵 (PE {pe_val:.1f} vs 行业 {benchmark_pe:.0f})"
        else:
            val_score = 15
            label = f"显著高估 (PE {pe_val:.1f} vs 行业 {benchmark_pe:.0f})"
    else:
        # Loss-making: use market cap as rough signal
        val_score = 40
        label = f"尚未盈利，无法用PE估值"
        if market_cap_mid and market_cap_mid < 2_000_000_000:
            val_score = 50
            label += "（小市值有一定想象空间）"
        elif market_cap_mid and market_cap_mid > 50_000_000_000:
            val_score = 30
            label += "（大市值需警惕估值泡沫）"

    return val_score, label


def score_underwriter_quality(underwriters: List[str]) -> Tuple[float, str]:
    """Score underwriter reputation. Lead underwriter (first) has more weight."""
    if not underwriters:
        return 25, "无保荐人信息"

    scores = []
    for i, uw in enumerate(underwriters):
        tier = UNDERWRITER_TIERS.get(uw, UNDERWRITER_TIERS.get(uw.strip(), 4))
        lo, hi = UNDERWRITER_TIER_SCORES.get(tier, (25, 49))
        s = (lo + hi) / 2
        # Lead receives 1.5x weight
        weight = 1.5 if i == 0 else 1.0
        scores.append((s, weight, uw))

    total_weight = sum(w for _, w, _ in scores)
    weighted_score = sum(s * w for s, w, _ in scores) / total_weight if total_weight > 0 else 25

    lead = underwriters[0]
    lead_tier = UNDERWRITER_TIERS.get(lead, UNDERWRITER_TIERS.get(lead.strip(), 4))
    tier_names = {1: "顶级", 2: "一线", 3: "二线", 4: "小型", 5: "未知"}
    explanation = f"保荐人: {', '.join(underwriters[:3])}（主导: {lead}, {tier_names[lead_tier]}）"

    return weighted_score, explanation


def score_cornerstone_investors(
    cornerstones: List[Dict[str, any]]
) -> Tuple[float, str]:
    """Score cornerstone investor quality and participation ratio."""
    if not cornerstones:
        return 20, "无基石投资者"

    # Participation ratio score
    total_pct = sum(cs.get("pct", 0) for cs in cornerstones)
    if total_pct > 50:
        pct_score = 100
    elif total_pct > 30:
        pct_score = 85
    elif total_pct > 15:
        pct_score = 65
    elif total_pct > 5:
        pct_score = 40
    else:
        pct_score = 15

    # Quality score
    qual_scores = []
    for cs in cornerstones:
        name = cs.get("name", "")
        tier = CORNERSTONE_TIERS.get(name, CORNERSTONE_TIERS.get(name.strip(), 5))
        cs_score = CORNERSTONE_TIER_SCORES.get(tier, 20)
        qual_scores.append(cs_score)

    avg_quality = sum(qual_scores) / len(qual_scores) if qual_scores else 20

    total = pct_score * 0.5 + avg_quality * 0.5
    names = ", ".join(c.get("name", "?") for c in cornerstones[:4])
    explanation = f"基石占比 {total_pct:.0f}%，机构: {names}"

    return total, explanation


def score_market_sentiment(
    recent_ipo_returns: Optional[List[float]] = None,
    hsi_change_1m: Optional[float] = None,
) -> Tuple[float, str]:
    """Score market sentiment based on recent IPO performance and HSI trend."""
    parts = []

    # Recent IPO first-day returns (60%)
    if recent_ipo_returns and len(recent_ipo_returns) > 0:
        avg_return = sum(recent_ipo_returns) / len(recent_ipo_returns)
        if avg_return > 30:
            ipo_score = 100
        elif avg_return > 15:
            ipo_score = 80
        elif avg_return > 5:
            ipo_score = 60
        elif avg_return > -5:
            ipo_score = 40
        elif avg_return > -15:
            ipo_score = 20
        else:
            ipo_score = 10
        parts.append(f"近{len(recent_ipo_returns)}只新股首日平均回报 {avg_return:+.1f}%")
    else:
        ipo_score = 50  # neutral if no data
        parts.append("无近期新股数据")
        ipo_score = 0  # will use 100% HSI weight

    # HSI trend (40%)
    if hsi_change_1m is not None:
        if hsi_change_1m > 5:
            hsi_score = 100
        elif hsi_change_1m > 2:
            hsi_score = 75
        elif hsi_change_1m > -2:
            hsi_score = 50
        elif hsi_change_1m > -5:
            hsi_score = 30
        else:
            hsi_score = 15
        parts.append(f"恒指月涨跌 {hsi_change_1m:+.1f}%")
    else:
        hsi_score = 50
        parts.append("无恒指数据")

    if recent_ipo_returns:
        total = ipo_score * 0.6 + hsi_score * 0.4
    else:
        total = hsi_score  # fallback to 100% HSI

    explanation = "；".join(parts)
    return total, explanation


def score_subscription_momentum(
    subscription_multiple: float,
) -> Tuple[float, str]:
    """Score based on current subscription multiple."""
    x = subscription_multiple

    if x < 0.5:
        score = 5
        label = f"认购不足 ({x:.1f}x)"
    elif x < 2:
        score = 15
        label = f"轻微超购 ({x:.1f}x)"
    elif x < 5:
        score = 30
        label = f"温和超购 ({x:.1f}x)"
    elif x < 15:
        score = 45
        label = f"中等热度 ({x:.1f}x)"
    elif x < 30:
        score = 60
        label = f"较热 ({x:.1f}x)"
    elif x < 50:
        score = 75
        label = f"热门 ({x:.1f}x)"
    elif x < 100:
        score = 88
        label = f"非常热门 ({x:.1f}x)"
    elif x < 200:
        score = 95
        label = f"极度火爆 ({x:.1f}x)"
    else:
        score = 100
        label = f"超级火爆 ({x:.1f}x)"

    return score, label


def score_use_of_proceeds(allocation_text: str) -> Tuple[float, str]:
    """Score based on how IPO proceeds will be used."""
    if not allocation_text or not allocation_text.strip():
        return 50, "无资金用途信息"

    text = allocation_text.lower()

    # Count positive vs negative keyword matches
    pos_count = sum(1 for kw in PROCEEDS_POSITIVE_KEYWORDS if kw in text)
    neg_count = sum(1 for kw in PROCEEDS_NEGATIVE_KEYWORDS if kw in text)

    if pos_count == 0 and neg_count == 0:
        return 50, "资金用途信息不明确"

    # Positive signals
    if pos_count >= 3 and neg_count == 0:
        score = 90
    elif pos_count >= 2 and neg_count <= 1:
        score = 75
    elif pos_count >= 1 and neg_count == 0:
        score = 65
    elif pos_count >= 1 and neg_count >= 1:
        score = 50
    elif pos_count == 0 and neg_count >= 2:
        score = 25
    elif pos_count == 0 and neg_count == 1:
        score = 40
    else:
        score = 50

    explanation = f"正面关键词 {pos_count} 个，负面 {neg_count} 个"
    if "研发" in text or "r&d" in text:
        explanation += "（含研发投入）"
    if any(kw in text for kw in ["偿债", "还债", "债务"]):
        explanation += "（含偿债用途）"

    return score, explanation
