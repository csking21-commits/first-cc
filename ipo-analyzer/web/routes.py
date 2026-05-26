"""Flask API routes for HK IPO Analyzer."""

import logging
from pathlib import Path
from flask import Blueprint, render_template, request, jsonify, current_app
from scraper.manager import ScraperManager
from engine.scorer import IpoScorer
from predictor.model import AllotmentPredictor

logger = logging.getLogger(__name__)


def create_bp() -> Blueprint:
    bp = Blueprint("main", __name__)

    # Lazy-init singletons
    _manager = None
    _scorer = None
    _predictor = None

    def get_manager() -> ScraperManager:
        nonlocal _manager
        if _manager is None:
            _manager = ScraperManager(
                cache_dir=current_app.config["CACHE_DIR"],
                manual_dir=current_app.config["MANUAL_DIR"],
            )
        return _manager

    def get_scorer() -> IpoScorer:
        nonlocal _scorer
        if _scorer is None:
            _scorer = IpoScorer()
        return _scorer

    def get_predictor() -> AllotmentPredictor:
        nonlocal _predictor
        if _predictor is None:
            _predictor = AllotmentPredictor()
        return _predictor

    @bp.route("/")
    def index():
        """Serve the single-page app."""
        return render_template("index.html")

    @bp.route("/api/ipos")
    def get_active_ipos():
        """Return list of all active IPOs with scores."""
        manager = get_manager()
        scorer = get_scorer()

        ipos_data = manager.get_active_ipos()
        result = []
        for ipo_dict in ipos_data:
            score_result = scorer.score(ipo_dict)
            result.append({
                "ipo": ipo_dict,
                "score": {
                    "total": score_result.total_score,
                    "recommendation": score_result.recommendation,
                    "recommendation_label": score_result.recommendation_label,
                    "factors": [
                        {
                            "name": fs.factor_name_cn,
                            "raw": fs.raw_score,
                            "weight": round(fs.weight * 100, 1),
                            "weighted": round(fs.weighted_score, 1),
                            "explanation": fs.explanation,
                        }
                        for fs in score_result.factor_scores
                    ],
                    "missing": score_result.missing_factors,
                    "warnings": score_result.warnings,
                },
            })

        # Sort by score descending
        result.sort(key=lambda x: x["score"]["total"], reverse=True)

        return jsonify({
            "ipos": result,
            "count": len(result),
        })

    @bp.route("/api/ipos/<stock_code>")
    def get_ipo_detail(stock_code: str):
        """Return full detail for a single IPO including score and allotment prediction."""
        manager = get_manager()
        scorer = get_scorer()
        predictor = get_predictor()

        ipos = manager.get_active_ipos()
        ipo_dict = None
        for ipo in ipos:
            if ipo.get("stock_code") == stock_code:
                ipo_dict = ipo
                break

        if not ipo_dict:
            return jsonify({"error": "IPO not found"}), 404

        score_result = scorer.score(ipo_dict)

        # Allotment prediction
        lot_size = ipo_dict.get("lot_size") or 100
        price_high = ipo_dict.get("offer_price_high") or 10
        mult = ipo_dict.get("subscription_multiple") or 1
        total_shares = ipo_dict.get("total_shares_offered")

        pred = predictor.predict(
            stock_code=ipo_dict.get("stock_code", ""),
            stock_name_cn=ipo_dict.get("stock_name_cn", ""),
            lot_size=lot_size,
            offer_price_high=price_high,
            subscription_multiple=mult,
            total_shares_offered=total_shares,
        )

        return jsonify({
            "ipo": ipo_dict,
            "score": {
                "total": score_result.total_score,
                "recommendation": score_result.recommendation,
                "recommendation_label": score_result.recommendation_label,
                "factors": [
                    {
                        "name": fs.factor_name_cn,
                        "raw": fs.raw_score,
                        "weight": round(fs.weight * 100, 1),
                        "weighted": round(fs.weighted_score, 1),
                        "explanation": fs.explanation,
                    }
                    for fs in score_result.factor_scores
                ],
                "missing": score_result.missing_factors,
                "warnings": score_result.warnings,
            },
            "allotment": {
                "subscription_multiple": pred.subscription_multiple,
                "notes": pred.notes,
                "tiers": [
                    {
                        "tier_id": tp.tier.tier_id,
                        "lots": tp.tier.lots,
                        "group": tp.tier.group,
                        "description": tp.tier.description,
                        "cost_hkd": round(tp.expected_cost_hkd, 2),
                        "win_rate_pct": tp.win_rate_pct,
                        "win_rate_min": tp.win_rate_min,
                        "win_rate_max": tp.win_rate_max,
                        "predicted_lots": tp.predicted_lots,
                        "recommendation": tp.recommendation,
                    }
                    for tp in pred.tiers
                ],
            },
        })

    @bp.route("/api/ipos/<stock_code>/refresh", methods=["POST"])
    def refresh_ipo(stock_code: str):
        """Force refresh of subscription data for an IPO."""
        manager = get_manager()
        result = manager.refresh_subscription_status(stock_code)
        if result:
            return jsonify({"success": True, "ipo": result})
        return jsonify({"error": "Refresh failed"}), 500

    @bp.route("/api/ipos/manual", methods=["POST"])
    def manual_ipo_entry():
        """Accept manually entered IPO data."""
        data = request.get_json(force=True)
        if not data:
            return jsonify({"error": "No data provided"}), 400

        required = ["stock_code", "stock_name_cn"]
        for field in required:
            if not data.get(field):
                return jsonify({"error": f"Missing required field: {field}"}), 400

        # Parse numeric fields
        numeric_fields = [
            "offer_price_low", "offer_price_high", "lot_size",
            "subscription_multiple", "margin_subscription_hkd",
            "market_cap_low", "market_cap_high", "total_shares_offered",
        ]
        for field in numeric_fields:
            if field in data and data[field] is not None and data[field] != "":
                try:
                    data[field] = float(data[field])
                    if field in ("lot_size", "total_shares_offered"):
                        data[field] = int(data[field])
                except (ValueError, TypeError):
                    data[field] = None

        # Parse list fields
        for field in ["revenue_history", "net_profit_history"]:
            if field in data and isinstance(data[field], str):
                try:
                    data[field] = [float(x.strip()) for x in data[field].split(",") if x.strip()]
                except (ValueError, TypeError):
                    data[field] = []

        # Parse underwriters
        if "underwriters" in data and isinstance(data["underwriters"], str):
            data["underwriters"] = [u.strip() for u in data["underwriters"].split(",") if u.strip()]

        # Parse cornerstones
        if "cornerstones" in data and isinstance(data["cornerstones"], str):
            cs_list = []
            for part in data["cornerstones"].split(","):
                part = part.strip()
                if ":" in part:
                    name, pct = part.split(":", 1)
                    try:
                        cs_list.append({"name": name.strip(), "pct": float(pct.strip())})
                    except ValueError:
                        cs_list.append({"name": name.strip(), "pct": 0})
                elif part:
                    cs_list.append({"name": part, "pct": 0})
            data["cornerstones"] = cs_list

        manager = get_manager()
        saved = manager.save_manual(data)

        scorer = get_scorer()
        score_result = scorer.score(saved)

        return jsonify({
            "success": True,
            "ipo": saved,
            "score": {
                "total": score_result.total_score,
                "recommendation": score_result.recommendation,
                "recommendation_label": score_result.recommendation_label,
            },
        })

    @bp.route("/api/market/sentiment")
    def get_market_sentiment():
        """Return market sentiment overview data."""
        return jsonify({
            "hsi_level": 19600,
            "hsi_change_1m": 3.2,
            "recent_ipo_returns": [8.5, -2.3, 15.0, 3.2, -0.8, 22.1, 6.7, -4.5, 12.0, 1.5],
            "avg_first_day_return": 6.14,
            "break_even_pct": 30.0,
            "updated": "2026-05-25",
        })

    return bp
