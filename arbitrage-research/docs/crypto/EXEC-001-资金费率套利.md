# 资金费率套利 — 详细可执行文档

**文档编号**: EXEC-001
**版本**: v1.0
**日期**: 2026-05-26
**作者**: 阿康
**目标读者**: 策略开发工程师、执行系统工程师
**前置文档**: EXEC-000 总体架构
**关联研究**: CR-001

---

## 1. 策略逻辑伪代码

```python
class FundingRateArbStrategy:
    """
    Delta中性资金费率套利
    
    核心: 现货买入 + 永续合约等量做空 = 锁定资金费率收入
    入场条件: 预测资金费率 > 阈值
    退出条件: 资金费率下降 或 出现更好的机会
    """
    
    SYMBOLS = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT"]
    EXCHANGES = ["binance", "bybit", "okx"]
    FUNDING_CHECK_INTERVAL = 60  # 秒
    
    def scan(self):
        """扫描所有交易对在所有交易所的资金费率"""
        opportunities = []
        for symbol in self.SYMBOLS:
            for exchange in self.EXCHANGES:
                rate = self.get_funding_rate(exchange, symbol)
                predicted_next = self.predict_next_rate(exchange, symbol)
                
                # 年化收益 = 费率 * 每天结算次数 * 365
                annualized = predicted_next * 3 * 365
                
                if annualized > self.MIN_ANNUALIZED_RETURN:
                    opportunities.append(Opportunity(
                        exchange=exchange,
                        symbol=symbol,
                        current_rate=rate,
                        predicted_rate=predicted_next,
                        annualized_return=annualized,
                        spot_price=self.get_spot(exchange, symbol),
                        perp_price=self.get_perp(exchange, symbol),
                    ))
        
        return sorted(opportunities, key=lambda o: o.annualized_return, reverse=True)
    
    def execute(self, opp: Opportunity):
        """执行 delta 中性建仓"""
        qty = self.calculate_position_size(opp)
        
        # Leg 1: 买入现货
        spot_order = OrderLeg(
            exchange=opp.exchange,
            symbol=opp.symbol,
            side=Side.BUY,
            quantity=qty,
            price_type=PriceType.LIMIT,
            limit_price=opp.spot_price * 1.0005,  # 0.05% slippage
        )
        
        # Leg 2: 做空永续合约
        perp_symbol = f"{opp.symbol}:USDT-PERP"  # 根据交易所调整
        perp_order = OrderLeg(
            exchange=opp.exchange,
            symbol=perp_symbol,
            side=Side.SELL,
            quantity=qty,
            price_type=PriceType.LIMIT,
            limit_price=opp.perp_price * 0.9995,
        )
        
        # 原子执行: 两腿几乎同时发送
        arb_order = ArbitrageOrder(
            strategy=StrategyType.FUNDING_RATE,
            legs=[spot_order, perp_order],
            timeout_s=10,
        )
        
        return self.order_manager.submit(arb_order)
    
    def monitor_and_exit(self, position: StrategyPosition):
        """监控持仓并在合适时退出"""
        while True:
            current_rate = self.get_funding_rate(
                position.legs[0].exchange, 
                position.legs[0].symbol
            )
            annualized = current_rate * 3 * 365
            
            # 退出条件
            if annualized < self.EXIT_THRESHOLD:
                self.close_position(position, reason="funding_rate_dropped")
                break
            
            # 更好的机会出现了(资金有限时的轮换逻辑)
            better_opp = self.find_better_opportunity(position)
            if better_opp:
                self.close_position(position, reason="rotation")
                self.execute(better_opp)
                break
            
            time.sleep(self.FUNDING_CHECK_INTERVAL)
    
    def calculate_position_size(self, opp: Opportunity) -> float:
        """基于凯利公式的仓位计算"""
        # 简化: 使用固定比例
        max_notional = self.total_capital * self.MAX_POSITION_PCT
        max_by_exchange = self.exchange_balance[opp.exchange] * 0.5
        
        return min(max_notional, max_by_exchange) / opp.spot_price
```

## 2. 资金费率预测模型

### 2.1 特征工程

```python
features = [
    # 历史费率
    "funding_rate_lag_1",      # 前一个结算周期
    "funding_rate_lag_2",
    "funding_rate_lag_3",
    "funding_rate_ma_8",       # 24小时均值
    
    # 市场微观结构
    "orderbook_imbalance",     # 买卖盘不平衡度
    "spread_bps",              # 买卖价差
    "volume_last_hour",        # 近1小时成交量
    "volume_vs_avg",           # 成交量 vs 日均
    
    # 价格动量
    "price_return_1h",         # 1小时收益率
    "price_return_24h",        # 24小时收益率
    "realized_volatility_1h",  # 已实现波动率
    
    # 跨所信号
    "rate_diff_vs_binance",    # 与币安费率的差
    "oi_change_pct",           # 持仓量变化率
]

target = "funding_rate_next"   # 下一个8小时的资金费率
```

### 2.2 简单预测模型（起步方案）

```python
# 不需要深度学习，一个简单的回归就足够
from sklearn.linear_model import RidgeCV
from sklearn.preprocessing import StandardScaler

class FundingRatePredictor:
    def __init__(self):
        self.models = {}  # 每个 symbol 一个模型
        
    def predict(self, symbol, features) -> float:
        if symbol not in self.models:
            return self.heuristic_predict(symbol, features)
        
        model = self.models[symbol]
        X_scaled = self.scalers[symbol].transform([features])
        return model.predict(X_scaled)[0]
    
    def heuristic_predict(self, symbol, features) -> float:
        """无模型时的启发式预测"""
        # 资金费率具有强自相关性
        # 简单用前三个周期的加权平均
        return (
            0.5 * features["funding_rate_lag_1"] +
            0.3 * features["funding_rate_lag_2"] +
            0.2 * features["funding_rate_lag_3"]
        )
```

## 3. 数据流设计

```
┌──────────┐   WebSocket    ┌──────────────┐
│ Binance  │───────────────▶│              │
│ Bybit    │───────────────▶│ Market Data  │
│ OKX      │───────────────▶│ Aggregator   │
└──────────┘                │              │
                            └──────┬───────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │    Funding Rate Monitor      │
                    │  (60s interval check)        │
                    └──────────────┬──────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │    Signal Generator          │
                    │  annualized > 15% → signal   │
                    └──────────────┬──────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │    Risk Check                │
                    │  balance/position/limit ok?  │
                    └──────────────┬──────────────┘
                                   │
                    ┌──────────────▼──────────────┐
                    │    Order Manager             │
                    │  submit spot + perp orders   │
                    └──────────────────────────────┘
```

## 4. 数据库表设计

```sql
-- 资金费率历史
CREATE TABLE funding_rates (
    id BIGSERIAL PRIMARY KEY,
    exchange VARCHAR(20) NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    funding_rate DOUBLE PRECISION NOT NULL,
    funding_timestamp TIMESTAMPTZ NOT NULL,
    next_funding_timestamp TIMESTAMPTZ,
    mark_price DOUBLE PRECISION,
    index_price DOUBLE PRECISION,
    collected_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_funding_rates_symbol_time 
    ON funding_rates(symbol, funding_timestamp DESC);
CREATE INDEX idx_funding_rates_exchange_symbol 
    ON funding_rates(exchange, symbol);

-- 策略交易记录
CREATE TABLE funding_rate_trades (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    symbol VARCHAR(20) NOT NULL,
    exchange VARCHAR(20) NOT NULL,
    
    -- 入场
    entry_time TIMESTAMPTZ NOT NULL,
    spot_entry_price DOUBLE PRECISION NOT NULL,
    perp_entry_price DOUBLE PRECISION NOT NULL,
    entry_funding_rate DOUBLE PRECISION NOT NULL,
    quantity DOUBLE PRECISION NOT NULL,
    
    -- 出场
    exit_time TIMESTAMPTZ,
    spot_exit_price DOUBLE PRECISION,
    perp_exit_price DOUBLE PRECISION,
    exit_funding_rate DOUBLE PRECISION,
    
    -- P&L
    spot_pnl DOUBLE PRECISION DEFAULT 0,
    perp_pnl DOUBLE PRECISION DEFAULT 0,
    funding_pnl DOUBLE PRECISION DEFAULT 0,
    total_pnl DOUBLE PRECISION DEFAULT 0,
    total_fee DOUBLE PRECISION DEFAULT 0,
    net_pnl DOUBLE PRECISION DEFAULT 0,
    
    status VARCHAR(20) DEFAULT 'open',  -- open, closed, force_closed
    close_reason VARCHAR(50),
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

## 5. 部署配置

```yaml
# docker-compose 策略服务
services:
  funding-rate-arb:
    build: ./strategies/funding_rate
    environment:
      - STRATEGY_ID=funding_rate_v1
      - MIN_ANNUALIZED_RETURN=0.15
      - MAX_POSITION_PCT=0.20
      - EXCHANGE_BINANCE_KEY=${BINANCE_KEY}
      - EXCHANGE_BINANCE_SECRET=${BINANCE_SECRET}
      - EXCHANGE_BYBIT_KEY=${BYBIT_KEY}
      - EXCHANGE_BYBIT_SECRET=${BYBIT_SECRET}
      - EXCHANGE_OKX_KEY=${OKX_KEY}
      - EXCHANGE_OKX_SECRET=${OKX_SECRET}
      - REDIS_URL=redis://redis:6379
      - DB_URL=postgresql://user:pass@postgres:5432/arbitrage
    depends_on:
      - redis
      - postgres
      - market-data-aggregator
    restart: always
    logging:
      driver: "json-file"
      options:
        max-size: "100m"
        max-file: "5"
```

## 6. 测试检查单

- [ ] 单交易所单币种建仓/平仓流程
- [ ] 费率结算日自动收付验证
- [ ] 极端费率跳变时的行为测试（0.01% → 0.5%）
- [ ] 现货腿成交但永续腿挂起 → 超时对冲
- [ ] 交易所 API 断连 → 自动重连 + 持仓保护
- [ ] 资金费率反转（多头付空头 → 空头付多头）
- [ ] 日终 P&L 对账（理论与实际偏差 < 2bps）
- [ ] 模拟 24 小时连续运行无内存泄漏

## 7. 监控指标

```python
# Prometheus metrics
METRICS = {
    "strategy_funding_rate_annualized": Gauge,  # 当前年化费率
    "strategy_funding_rate_pnl": Counter,        # 累计 P&L
    "strategy_funding_rate_positions": Gauge,    # 当前持仓数
    "strategy_funding_rate_exposure": Gauge,     # 总敞口(应为0)
    "strategy_funding_rate_execution_latency": Histogram,  # 执行延迟
    "strategy_funding_rate_slippage": Histogram, # 滑点
}
```

## 8. 预期交付物

1. `funding_rate_scanner.py` — 费率扫描与信号生成
2. `funding_rate_executor.py` — 建仓/平仓执行
3. `funding_rate_predictor.py` — 费率预测模型
4. `funding_rate_monitor.py` — 持仓监控与退出
5. `funding_rate_reconciliation.py` — P&L 对账
6. `tests/test_funding_rate.py` — 单元测试 + 集成测试
7. `config/funding_rate.yaml` — 策略配置
8. Grafana Dashboard JSON

---

**预计开发时间**: 8-10 人天
**上线标准**: Paper trading 72h 利润 > 预期 80%, 无异常
