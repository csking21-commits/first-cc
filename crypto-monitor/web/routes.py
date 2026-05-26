"""API routes for watchlist management."""

from flask import Blueprint, jsonify, render_template, request

from monitor.watchlist import WatchEntry


def create_blueprint(config, binance_client, watchlist, monitor, alerter):
    bp = Blueprint("crypto", __name__)

    @bp.route("/")
    def index():
        return render_template("index.html")

    @bp.route("/api/watchlist", methods=["GET"])
    def list_entries():
        entries = watchlist.get_all()
        return jsonify([e.to_dict() for e in entries])

    @bp.route("/api/watchlist", methods=["POST"])
    def add_entry():
        data = request.get_json(silent=True)
        if not data or "symbol" not in data:
            return jsonify({"error": "缺少 symbol 参数"}), 400

        symbol = data["symbol"].strip().upper()
        above = data.get("threshold_above")
        below = data.get("threshold_below")

        if above is not None:
            above = float(above)
        if below is not None:
            below = float(below)

        if above is None and below is None:
            return jsonify({"error": "至少需要设置一个价格阈值（高于或低于）"}), 400

        entry = WatchEntry(
            symbol=symbol,
            threshold_above=above,
            threshold_below=below,
        )
        try:
            watchlist.add(entry)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400

        # Restart monitor to pick up new subscriptions
        monitor.restart()
        return jsonify(entry.to_dict()), 201

    @bp.route("/api/watchlist/<symbol>", methods=["DELETE"])
    def remove_entry(symbol):
        ok = watchlist.remove(symbol)
        if not ok:
            return jsonify({"error": f"交易对 {symbol} 不存在"}), 404
        monitor.restart()
        return jsonify({"message": f"已移除 {symbol.upper()}"})

    @bp.route("/api/watchlist/<symbol>", methods=["PUT"])
    def update_entry(symbol):
        data = request.get_json(silent=True)
        if not data:
            return jsonify({"error": "请求体为空"}), 400

        kwargs = {}
        if "threshold_above" in data:
            kwargs["threshold_above"] = data["threshold_above"]
        if "threshold_below" in data:
            kwargs["threshold_below"] = data["threshold_below"]
        if "enabled" in data:
            kwargs["enabled"] = bool(data["enabled"])

        try:
            entry = watchlist.update(symbol, **kwargs)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400

        monitor.restart()
        return jsonify(entry.to_dict())

    @bp.route("/api/symbols/search")
    def search_symbols():
        q = request.args.get("q", "").strip()
        if len(q) < 1:
            return jsonify([])
        results = binance_client.search_symbols(q)
        return jsonify(results)

    @bp.route("/api/status")
    def status():
        entries = watchlist.get_all()
        active = sum(1 for e in entries if e.enabled)
        return jsonify({
            "running": monitor.is_running(),
            "total_symbols": len(entries),
            "active_symbols": active,
            "provider": config.ALERT_PROVIDER,
            "phone": config.PHONE_NUMBER[:6] + "****" if config.PHONE_NUMBER else "(未设置)",
        })

    @bp.route("/api/alert", methods=["POST"])
    def receive_alert():
        """Receive alert from the standalone HTML page and trigger a phone call."""
        data = request.get_json(silent=True)
        if not data:
            return jsonify({"error": "请求体为空"}), 400

        symbol = data.get("symbol", "")
        price = data.get("price", 0)
        direction = data.get("direction", "")
        phone = data.get("phone", config.PHONE_NUMBER)

        if not phone:
            return jsonify({"error": "未设置电话号码"}), 400

        ok = alerter.call(phone, symbol, float(price), "above" if "高于" in direction else "below")
        return jsonify({"success": ok, "provider": config.ALERT_PROVIDER})

    return bp
