"""Crypto Monitor (行情提醒) — Cryptocurrency price monitoring with phone alerts.

Usage:
    python run.py
    Then open http://127.0.0.1:5001 in your browser.
"""

import logging
import sys
from pathlib import Path


def main():
    project_root = Path(__file__).parent
    sys.path.insert(0, str(project_root))

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    from config import ConfigError, load_config
    from monitor.alerter import create_alerter
    from monitor.binance_client import BinanceClient
    from monitor.monitor_loop import MonitorLoop
    from monitor.watchlist import WatchlistManager
    from web.app import create_app

    try:
        config = load_config(project_root)
    except ConfigError as e:
        print(f"配置错误: {e}")
        print("请检查 .env 文件中的配置项。参考 .env.example。")
        sys.exit(1)

    binance_client = BinanceClient(config)
    watchlist = WatchlistManager(config.DATA_DIR, binance_client=binance_client)
    alerter = create_alerter(config)
    monitor = MonitorLoop(binance_client, watchlist, alerter, config)

    monitor.start()

    app = create_app(config, binance_client, watchlist, monitor, alerter)

    print()
    print("=" * 50)
    print("  加密货币行情提醒  Crypto Monitor")
    print(f"  告警方式: {config.ALERT_PROVIDER}")
    print(f"  通知电话: {config.PHONE_NUMBER or '(未设置)'}")
    print("  http://127.0.0.1:5001")
    print("=" * 50)
    print()

    try:
        app.run(host="127.0.0.1", port=5001, debug=False)
    except KeyboardInterrupt:
        print("\n正在关闭...")
    finally:
        monitor.stop()


if __name__ == "__main__":
    main()
