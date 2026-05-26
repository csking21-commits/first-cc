"""Background monitoring engine — REST polling + threshold checks + alert dispatch."""

import logging
import queue
import threading
import time
from datetime import datetime

logger = logging.getLogger(__name__)


class MonitorLoop:
    """Runs in a background daemon thread: polls Binance REST API,
    checks price thresholds, and dispatches phone alerts via a queue."""

    def __init__(self, binance_client, watchlist, alerter, config):
        self._client = binance_client
        self._watchlist = watchlist
        self._alerter = alerter
        self._config = config
        self._running = False
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._alert_queue: queue.Queue = queue.Queue()
        self._consumer_thread: threading.Thread | None = None
        self._poll_interval = getattr(config, "POLL_INTERVAL", 4)

    def start(self):
        if self._running:
            return
        self._running = True
        self._stop_event.clear()

        self._consumer_thread = threading.Thread(
            target=self._consume_alerts, daemon=True, name="alerter-consumer"
        )
        self._consumer_thread.start()

        self._thread = threading.Thread(
            target=self._run, daemon=True, name="monitor-loop"
        )
        self._thread.start()
        logger.info("监控循环已启动 (REST 轮询, 间隔 %ds)", self._poll_interval)

    def stop(self):
        self._running = False
        self._stop_event.set()
        logger.info("监控循环已停止")

    def restart(self):
        self.stop()
        time.sleep(0.5)
        self.start()

    def is_running(self) -> bool:
        return self._running

    # ── Internal ──────────────────────────────────────────────────

    def _run(self):
        while self._running:
            symbols = [
                e.symbol for e in self._watchlist.get_all() if e.enabled
            ]
            if not symbols:
                self._stop_event.wait(5)
                continue

            try:
                prices = self._client.get_prices(symbols)
                for symbol, price in prices.items():
                    self._handle_price(symbol, price)
            except Exception as e:
                logger.warning("价格获取失败: %s", e)

            self._stop_event.wait(self._poll_interval)

    def _handle_price(self, symbol: str, price: float):
        entry = self._watchlist.get(symbol)
        if entry is None or not entry.enabled:
            return

        self._watchlist.update_price(symbol, price)

        triggered = False
        direction = None

        if entry.threshold_above is not None and price > entry.threshold_above:
            triggered = True
            direction = "above"
        elif entry.threshold_below is not None and price < entry.threshold_below:
            triggered = True
            direction = "below"

        if not triggered:
            return

        now = datetime.now()
        if entry.last_alerted_at:
            try:
                last = datetime.fromisoformat(entry.last_alerted_at)
                cooldown = self._config.ALERT_COOLDOWN_SECONDS
                if (now - last).total_seconds() < cooldown:
                    return
            except (ValueError, TypeError):
                pass

        logger.info("阈值触发: %s = $%.2f (%s)", symbol, price, direction)
        self._alert_queue.put((entry.symbol, price, direction))
        self._watchlist.record_alert(symbol)

    def _consume_alerts(self):
        """Drain the alert queue and dispatch phone calls. Runs in its own daemon thread."""
        while self._running:
            try:
                symbol, price, direction = self._alert_queue.get(timeout=2)
            except queue.Empty:
                continue

            phone = self._config.PHONE_NUMBER
            if not phone:
                logger.warning("PHONE_NUMBER 未设置，跳过电话告警")
                continue

            try:
                ok = self._alerter.call(phone, symbol, price, direction)
                if ok:
                    logger.info("告警已发送: %s $%.2f (%s) -> %s", symbol, price, direction, phone[-4:])
                else:
                    logger.error("告警发送失败: %s", symbol)
            except Exception as e:
                logger.error("告警处理异常: %s", e)
