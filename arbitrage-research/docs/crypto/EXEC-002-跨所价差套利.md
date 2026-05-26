# 跨交易所价差套利 — 详细可执行文档

**文档编号**: EXEC-002
**版本**: v1.0
**日期**: 2026-05-26
**作者**: 阿康
**目标读者**: 策略开发工程师、执行系统工程师
**前置文档**: EXEC-000, EXEC-001
**关联研究**: CR-002

---

## 1. 策略逻辑伪代码

```python
class CrossExchangeSpreadArb:
    """
    跨交易所现货价差套利
    
    同时监控 N 个交易所的 M 个币种
    当价差 > 交易成本时触发套利
    双边持仓模式(资金已就位),无需链上转账
    """
    
    SYMBOLS = [
        "BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT",
        "XRP/USDT", "DOGE/USDT", "ADA/USDT", "AVAX/USDT",
        "DOT/USDT", "LINK/USDT", "MATIC/USDT", "UNI/USDT",
        "LTC/USDT", "OP/USDT", "ARB/USDT", "APT/USDT",
        "NEAR/USDT", "FIL/USDT", "PEPE/USDT", "WIF/USDT",
    ]
    
    EXCHANGES = ["binance", "bybit", "okx", "kucoin", "gate"]
    
    # C(n,2) = 10 个交易所对 × 20 个币种 = 200 个监控通道
    # 每个通道维护两个交易所的 Best Bid/Ask
    
    def __init__(self):
        self.orderbooks = {}  # exchange → symbol → OrderBook
        self.spread_matrix = {}  # symbol → list[SpreadOpportunity]
        
    def on_orderbook_update(self, exchange: str, symbol: str, book: OrderBook):
        """WebSocket 回调: 每次 OrderBook 更新时触发"""
        self.orderbooks[exchange][symbol] = book
        
        # 计算该 symbol 在所有交易所对之间的价差
        for ex1, ex2 in combinations(self.EXCHANGES, 2):
            if symbol not in self.orderbooks[ex1]: continue
            if symbol not in self.orderbooks[ex2]: continue
            
            book1 = self.orderbooks[ex1][symbol]
            book2 = self.orderbooks[ex2][symbol]
            
            # 价差方向1: ex1买入 → ex2卖出
            spread1 = self.calc_spread(book1.ask, book2.bid, ex1, ex2, symbol)
            # 价差方向2: ex2买入 → ex1卖出  
            spread2 = self.calc_spread(book2.ask, book1.bid, ex2, ex1, symbol)
            
            self.evaluate(spread1)
            self.evaluate(spread2)
    
    def calc_spread(self, buy_price, sell_price, buy_ex, sell_ex, symbol):
        """计算扣除所有成本后的净价差"""
        buy_fee = self.fee_schedule[buy_ex]  # VIP费率
        sell_fee = self.fee_schedule[sell_ex]
        
        gross_spread = sell_price - buy_price
        gross_spread_bps = gross_spread / buy_price * 10000
        
        # 总成本
        total_cost = buy_price * buy_fee + sell_price * sell_fee
        total_cost_bps = total_cost / buy_price * 10000
        
        net_spread_bps = gross_spread_bps - total_cost_bps
        
        return SpreadSignal(
            symbol=symbol,
            buy_exchange=buy_ex,
            sell_exchange=sell_ex,
            buy_price=buy_price,
            sell_price=sell_price,
            gross_bps=gross_spread_bps,
            cost_bps=total_cost_bps,
            net_bps=net_spread_bps,
            timestamp=time.now(),
        )
    
    def evaluate(self, signal: SpreadSignal):
        """评估信号是否可执行"""
        if signal.net_bps < MIN_SPREAD_BPS:
            return
        
        # 检查是否有足够的余额
        buy_balance = self.balance[signal.buy_exchange]["USDT"]
        sell_balance = self.balance[signal.sell_exchange][signal.symbol]
        
        trade_size = min(
            buy_balance * 0.5,                         # 买单不超过USDT余额50%
            sell_balance * signal.sell_price,           # 卖单不超过币余额
            signal.buy_price * 100,                     # 滑点控制: 最多吃掉100个档位
            self.position_limit(signal.symbol),         # 单币仓位上限
        )
        
        if trade_size < self.MIN_TRADE_SIZE:
            return
        
        signal.trade_size = trade_size
        signal.expected_profit = trade_size * signal.net_bps / 10000
        
        # 去重: 同一交易对在冷却期内不重复
        key = f"{signal.symbol}:{signal.buy_exchange}:{signal.sell_exchange}"
        if key in self.recent_trades and \
           time.time() - self.recent_trades[key] < COOLDOWN_SEC:
            return
        
        self.execute(signal)
    
    def execute(self, signal: SpreadSignal):
        """双边同时下单"""
        qty = signal.trade_size / signal.buy_price  # 以 base currency 计
        
        buy_leg = OrderLeg(
            exchange=signal.buy_exchange,
            symbol=signal.symbol,
            side=Side.BUY,
            quantity=qty,
            price_type=PriceType.LIMIT,
            limit_price=signal.buy_price * 1.0003,  # 比当前 ask 高 0.03%
        )
        
        sell_leg = OrderLeg(
            exchange=signal.sell_exchange,
            symbol=signal.symbol,
            side=Side.SELL,
            quantity=qty,
            price_type=PriceType.LIMIT,
            limit_price=signal.sell_price * 0.9997,  # 比当前 bid 低 0.03%
        )
        
        # 两腿并发,同时发送
        arb_order = ArbitrageOrder(
            strategy=StrategyType.CROSS_EXCHANGE_SPOT,
            legs=[buy_leg, sell_leg],
            timeout_s=5,  # 5秒超时
            on_partial_fill=self.handle_partial_fill,
            on_leg_fail=self.handle_leg_fail,
        )
        
        result = self.order_manager.submit(arb_order)
        
        if result.status == OrderStatus.FILLED:
            self.record_trade(signal, result)
            # 标记冷却
            key = f"{signal.symbol}:{signal.buy_exchange}:{signal.sell_exchange}"
            self.recent_trades[key] = time.time()
    
    def handle_partial_fill(self, order: ArbitrageOrder):
        """一腿部分成交时的处理"""
        # 对于部分成交,取消剩余,以少的那腿为准
        min_fill = min(leg.filled_qty for leg in order.legs)
        # 取消各腿未成交部分
        for leg in order.legs:
            if leg.filled_qty > min_fill:
                self.cancel_excess(leg, leg.filled_qty - min_fill)
        order.final_qty = min_fill
        order.status = OrderStatus.FILLED
    
    def handle_leg_fail(self, order: ArbitrageOrder):
        """一腿失败时的紧急处理"""
        # 最坏情况: 买了但卖不掉 → 立即市价在买入所卖出
        # 或者: 卖了但买不到 → 立即市价在卖出所买入
        filled_leg = next(leg for leg in order.legs if leg.status == LegStatus.FILLED)
        
        # 在同一交易所反向市价平仓
        hedge_order = OrderLeg(
            exchange=filled_leg.exchange,
            symbol=filled_leg.symbol,
            side=filled_leg.side.opposite(),
            quantity=filled_leg.filled_qty,
            price_type=PriceType.MARKET,
        )
        
        self.order_manager.submit_single(hedge_order, urgent=True)
        # 记录此次失败 + 对冲损失
        self.alert_manager.send_alert(
            level="warning",
            message=f"Cross-ex arb leg failed, hedged. Loss: {hedge_loss}"
        )
```

## 2. 性能要求

```python
# 延迟预算
LATENCY_BUDGET = {
    "ws_message_to_signal": 10,   # ms: 收到行情到生成信号
    "signal_to_order_sent": 5,    # ms: 信号到订单发出
    "order_roundtrip": 50,        # ms: 订单到成交回报
    "total_p99": 100,             # ms: 端到端 P99
}

# 系统必须满足:
# - OrderBook 处理: 100K updates/s
# - 信号计算: < 10ms (200 个通道)
# - 并发下单: 支持 50 笔/秒
```

## 3. OrderBook 数据结构

```python
class OrderBook:
    """内存中的订单簿快照"""
    
    def __init__(self, max_depth=100):
        self.bids: SortedDict[float, float] = SortedDict()  # price → qty, 降序
        self.asks: SortedDict[float, float] = SortedDict()  # price → qty, 升序
        self.max_depth = max_depth
        self.sequence = 0
        self.exchange = ""
        self.symbol = ""
        self.last_update = 0.0
    
    def apply_update(self, side, price, qty):
        """应用单档更新"""
        book_side = self.bids if side == "bid" else self.asks
        if qty == 0:
            book_side.pop(price, None)
        else:
            book_side[price] = qty
        self.sequence += 1
        self.last_update = time.time()
    
    def get_vwap(self, side, qty) -> float:
        """获取成交量加权平均价"""
        book_side = self.bids if side == "buy" else self.asks
        remaining = qty
        total_cost = 0.0
        for price, size in book_side.items():
            filled = min(remaining, size)
            total_cost += filled * price
            remaining -= filled
            if remaining <= 0:
                break
        return total_cost / (qty - remaining) if qty > remaining else None
    
    @property
    def best_bid(self): return self.bids.peekitem(0)[0] if self.bids else None
    
    @property 
    def best_ask(self): return self.asks.peekitem(0)[0] if self.asks else None
    
    @property
    def mid(self): return (self.best_bid + self.best_ask) / 2 if self.best_bid and self.best_ask else None
    
    @property
    def spread_bps(self): 
        return (self.best_ask - self.best_bid) / self.mid * 10000 if self.mid else None
```

## 4. 再平衡策略

跨所套利会导致各交易所余额失衡（一直在 A 所买、B 所卖 → A 所 USDT 耗尽、B 所 BTC 耗尽）。

```python
class RebalanceManager:
    """跨交易所资金再平衡"""
    
    def check_and_rebalance(self):
        for symbol in self.SYMBOLS:
            balances = {ex: self.get_balance(ex, symbol) for ex in self.EXCHANGES}
            usdt_balances = {ex: self.get_balance(ex, "USDT") for ex in self.EXCHANGES}
            
            # 计算目标持仓: 各所的币余额应该均等
            total_coin = sum(balances.values())
            target_per_exchange = total_coin / len(self.EXCHANGES)
            
            for ex, bal in balances.items():
                deviation = bal - target_per_exchange
                
                # 偏差 > 20% → 需要再平衡
                if abs(deviation) > target_per_exchange * 0.2:
                    if deviation > 0:
                        # 该所太多,转到其他所
                        self.transfer(ex, self.find_deficit_ex(balances), symbol, deviation)
                    else:
                        # 该所太少,从其他所转入
                        self.transfer(self.find_surplus_ex(balances), ex, symbol, -deviation)
```

## 5. 测试检查单

- [ ] 2 个交易所间 1 个交易对全链路测试
- [ ] 5 个交易所间 20 个交易对并发扫描
- [ ] 单腿失败对冲逻辑（模拟买入成功卖出失败）
- [ ] 部分成交处理（模拟只成交 50%）
- [ ] OrderBook WebSocket 断线重连 → 校验序列号
- [ ] 极端行情下（闪崩）的价差异常过滤
- [ ] 再平衡流程 → 自动转账验证
- [ ] 交易所 API 限频 → 自适应降频
- [ ] 72h 模拟运行 → 利润与预期偏差 < 10%
- [ ] 延迟 P99 < 100ms

## 6. 开发任务拆分

| 任务 | 负责人 | 预估工时 | 依赖 |
|------|--------|---------|------|
| OrderBook Manager | 数据组 | 16h | — |
| WebSocket Feed (5 所) | 数据组 | 8h | — |
| 价差计算引擎 | 策略组 | 12h | OrderBook |
| 信号去重 & 冷却 | 策略组 | 4h | 价差引擎 |
| 双边下单执行 | 执行组 | 16h | OMS |
| 单腿失败对冲 | 执行组 | 8h | 双边下单 |
| 余额检查 & 风控 | 风控组 | 6h | OMS |
| 再平衡模块 | 执行组 | 8h | 余额检查 |
| 集成测试 | QA | 12h | 全部 |
| Grafana Dashboard | 基础组 | 4h | Metrics |

**总工时**: 94h ≈ 2.5 周（2人并行）

---

**阿康签名**: 本策略是 P0 优先级，建议与资金费率套利并行开发，共享底层 OrderBook 和 OMS 基础设施。
