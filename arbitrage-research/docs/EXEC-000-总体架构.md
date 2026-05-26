# 套利交易系统 — 总体架构可执行文档

**文档编号**: EXEC-000
**版本**: v1.0
**日期**: 2026-05-26
**作者**: 阿康（市场研究）
**目标读者**: 产品研发团队
**状态**: 待评审 → 开发

---

## 0. 文档导航

本系列文档覆盖从架构到各策略模块的完整技术方案：

| 文档 | 内容 | 优先级 |
|------|------|--------|
| EXEC-000 | 总体架构（本文档） | — |
| EXEC-001 | 资金费率套利模块 | P0 |
| EXEC-002 | 跨交易所价差套利模块 | P0 |
| EXEC-003 | 三角套利模块 | P1 |
| EXEC-004 | DEX-CEX 套利模块 | P1 |
| EXEC-005 | 可转债套利模块 | P1 |
| EXEC-006 | ETF/期现套利模块 | P1 |
| EXEC-007 | 电商套利模块 | P2 |
| EXEC-008 | 统一风控系统 | P0 |
| EXEC-009 | 数据基础设施 | P0 |

---

## 1. 系统总体架构

```
┌─────────────────────────────────────────────────────────┐
│                    Gateway Layer                         │
│         API Gateway / Auth / Rate Limiting               │
├────────┬────────┬────────┬────────┬────────┬────────────┤
│Crypto  │TradFi  │Ecom    │Risk    │Data    │Monitoring  │
│Engine  │Engine  │Engine  │Engine  │Pipeline│& Alerting  │
├────────┴────────┴────────┴────────┴────────┴────────────┤
│                    Event Bus (Kafka/Redis)               │
├────────┬────────┬────────┬────────┬────────┬────────────┤
│Market  │Order   │Position│P&L     │Recon-  │Report      │
│Data    │Manager │Manager │Tracker │ciliation│Generator   │
├────────┴────────┴────────┴────────┴────────┴────────────┤
│                 Infrastructure Layer                     │
│      K8s Cluster / DB Cluster / Cache Cluster            │
└─────────────────────────────────────────────────────────┘
```

## 2. 技术栈推荐

```yaml
core:
  language: Python 3.12+ (策略) + Rust/Go (执行层极速路径)
  
data:
  market_data: CCXT (crypto) + 券商API (tradfi) + 爬虫 (ecom)
  streaming: Redis Streams / Kafka
  database: 
    - TimescaleDB (时序行情)
    - PostgreSQL (交易记录、仓位)
    - Redis (实时状态、缓存)
    
execution:
  crypto: CCXT async + WebSocket private channels
  tradfi: 券商 PB API / FIX protocol / XTP
  ecom: Playwright/Selenium + 平台API
  
risk:
  engine: 自建 Python risk engine
  limits: Redis实时检查
  
monitoring:
  metrics: Prometheus + Grafana
  alerts: Telegram/PagerDuty
  logging: ELK Stack
```

## 3. 核心数据模型

### 3.1 统一订单模型

```python
@dataclass
class ArbitrageOrder:
    """统一的套利订单模型"""
    id: str                          # UUID
    strategy: StrategyType           # FUNDING_RATE | CROSS_EXCHANGE | TRIANGULAR | ...
    market: MarketType               # CRYPTO | TRADFI | ECOM
    legs: list[OrderLeg]             # 多腿订单
    status: OrderStatus
    expected_profit: Decimal
    expected_profit_bps: float
    entry_time: datetime
    timeout_s: int
    
@dataclass  
class OrderLeg:
    """单腿订单"""
    exchange: str
    symbol: str
    side: Side                       # BUY | SELL
    quantity: Decimal
    price_type: PriceType            # LIMIT | MARKET | TWAP
    limit_price: Decimal | None
    filled_qty: Decimal = 0
    avg_fill_price: Decimal | None = None
    status: LegStatus
```

### 3.2 仓位模型

```python
@dataclass
class Position:
    strategy: StrategyType
    symbol: str
    exchange: str
    net_qty: Decimal                # 净持仓量
    avg_entry: Decimal
    mark_price: Decimal
    unrealized_pnl: Decimal
    realized_pnl: Decimal
    
@dataclass
class StrategyPosition:
    """策略级组合视图"""
    strategy: StrategyType
    legs: list[Position]
    net_delta: Decimal              # 净 Delta 敞口
    net_gamma: Decimal
    net_theta: Decimal
    total_pnl: Decimal
```

## 4. 执行流程标准

所有策略统一遵循以下状态机：

```
IDLE → SCANNING → SIGNAL_DETECTED → RISK_CHECK → 
  EXECUTING → PARTIALLY_FILLED → FILLED → 
  MONITORING → CLOSING → CLOSED
  
异常分支:
  EXECUTING → LEG_FAILED → EMERGENCY_HEDGE → CLOSED
  MONITORING → TIMEOUT → FORCE_CLOSE → CLOSED
```

## 5. Phase 1 交付清单

### P0 — 必须在 Week 1-3 完成

| 模块 | 功能 | 负责 | 预估工时 |
|------|------|------|---------|
| 数据基础 | CCXT WebSocket 行情接入 | 数据组 | 3天 |
| 数据基础 | 多交易所 OrderBook 维护 | 数据组 | 3天 |
| 数据基础 | 历史行情存储（TimescaleDB） | 数据组 | 2天 |
| 执行基础 | 统一订单管理（OMS） | 执行组 | 5天 |
| 执行基础 | 多交易所下单适配层 | 执行组 | 5天 |
| 策略-费率 | 资金费率监控 + 信号生成 | 策略组 | 3天 |
| 策略-费率 | 现货-永续对冲执行 | 策略组 | 5天 |
| 策略-价差 | 跨所价差扫描引擎 | 策略组 | 5天 |
| 策略-价差 | 双边同时下单执行 | 策略组 | 5天 |
| 风控 | 仓位限额 + 止损 | 风控组 | 3天 |
| 风控 | 交易所余额检查 | 风控组 | 2天 |
| 监控 | Prometheus metrics | 基础组 | 2天 |
| 监控 | Grafana Dashboard | 基础组 | 2天 |

**Week 1 里程碑**: 行情数据管道打通，单交易所下单可用
**Week 2 里程碑**: 资金费率套利策略端到端跑通（paper trading）
**Week 3 里程碑**: 跨所价差策略上线，小资金实盘

---

## 6. API 接口规范（部分）

### 6.1 获取策略状态

```
GET /api/v1/strategies
Response:
{
  "strategies": [
    {
      "id": "funding_rate_v1",
      "status": "running",
      "uptime_hours": 72.5,
      "total_pnl_usd": 12500.50,
      "sharpe_30d": 3.2,
      "positions": [...]
    }
  ]
}
```

### 6.2 风控参数热更新

```
PUT /api/v1/risk/limits
Body:
{
  "strategy": "funding_rate_v1",
  "max_position_pct": 0.25,
  "max_single_exchange_pct": 0.15,
  "stop_loss_pct": 0.05
}
```

---

## 7. 下一步

1. **评审本架构** — 由研发团队 review 技术选型和接口
2. **确认数据源接入优先级** — 先接哪些交易所/数据源
3. **开始 EXEC-001 详细设计** — 资金费率套利的详细实现方案
4. **搭建 CI/CD** — 自动化测试和部署管道

---

*阿康将继续产出各策略的详细可执行文档（EXEC-001 ~ EXEC-009），以及每日市场扫描报告。*
