# ADR 与跨境套利 — 可行性研究报告

**报告编号**: TRF-004
**日期**: 2026-05-26
**研究员**: 阿康
**状态**: 可执行 ✅（需多市场交易权限）

---

## 一、策略概述

存托凭证（ADR/GDR）与本土股票之间存在持续价差。理论上，ADR 与正股 1:1 对应，但在不同市场、不同时区交易，价差频繁出现。

**套利方向**:
```
ADR 溢价: ADR价格 > 正股价格 × 汇率 / ADR比例
  → 买入正股(本土市场) + 卖出 ADR(美国市场)

ADR 折价: ADR价格 < 正股价格 × 汇率 / ADR比例
  → 买入 ADR + 卖出正股
```

## 二、市场扫描

### 2.1 主要 ADR 市场

| 类型 | 市场 | 代表标的 | 日均价差 | 年化收益 | 容量 |
|------|------|---------|---------|---------|------|
| 中概股 ADR | US↔HK | BABA, JD, NIO, BIDU | 0.5-3% | 20-60% | $200M+ |
| 港股 ADR | US↔HK | 腾讯, 汇丰, 友邦 | 0.1-0.5% | 8-20% | $100M+ |
| 欧股 ADR | US↔EU | SAP, ASML, NVS | 0.1-0.5% | 8-20% | $50M+ |
| 日股 ADR | US↔JP | TM, SONY, MFG | 0.1-0.5% | 8-20% | $50M+ |
| 拉美 ADR | US↔LatAm | PBR, VALE, BABA | 0.5-2% | 15-40% | $20M |

### 2.2 价差来源分析

| 来源 | 中概股 | 发达市场 |
|------|--------|---------|
| 时区错位 | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ |
| 做空限制 | ⭐⭐⭐⭐⭐ | ⭐⭐ |
| 资本管制 | ⭐⭐⭐⭐⭐ | ⭐ |
| 投资者情绪差异 | ⭐⭐⭐⭐ | ⭐⭐ |
| 汇率波动 | ⭐⭐⭐ | ⭐⭐⭐ |
| 流动性差异 | ⭐⭐⭐ | ⭐⭐ |

### 2.3 中概股 ADR 高溢价深层原因

```
中国市场:
  - A/H 股不能自由做空
  - 涨跌停限制
  - T+1 结算
  - 资本管制(沪港通额度)

美股市场:
  - 可以做空 ADR
  - 无涨跌停
  - T+2 结算
  - 资本自由流动

→ 导致 ADR 可以反映定价偏差，但无法通过做多正股+做空ADR快速消除
→ 偏差可持续数天甚至数周
```

## 三、技术框架

### 3.1 同步监控

```python
class ADRMonitor:
    def watch_pair(self, adr_ticker: str, local_ticker: str, ratio: float):
        """
        ratio: 1 ADR = ratio 股正股
        如 BABA: 1 ADR = 8 股港股
        """
        adr_price = self.get_us_price(adr_ticker)
        local_price = self.get_local_price(local_ticker)
        fx_rate = self.get_fx_rate()
        
        implied_adr = local_price * ratio * fx_rate
        spread_pct = (adr_price / implied_adr - 1) * 100
        
        if abs(spread_pct) > self.threshold:
            self.signal(adr_ticker, local_ticker, spread_pct)
```

### 3.2 关键参数

```python
MIN_SPREAD_BPS = 50           # 最小 50bps 价差
MAX_POSITION_HOLDING_HOURS = 72  # 最长持仓(时区错位限制)
FX_HEDGE_ENABLED = True       # 汇率对冲开启
SHORT_SELL_CHECK = True       # 融券可用性检查
LOCAL_MARKET_ACCESS = {       # 已接入市场
    "HK": True,               # 港股
    "CN": True,               # A 股
    "JP": False,              # 日股(待接入)
    "KR": False,              # 韩国(待接入)
    "EU": True,               # 欧股
}
```

## 四、风险矩阵

| 风险 | 级别 | 描述 | 对策 |
|------|------|------|------|
| 做空限制 | **高** | ADR 无券可融 | 提前维护融券池 |
| 汇率风险 | 中 | ADR 以美元计价 | 用 NDF/远期锁定汇率 |
| 时区风险 | 中 | 不同市场交易时间错位 | 一侧挂单等另一侧开盘 |
| 政策风险 | **高** | 中概股退市风险 | 选香港双重上市标的 |
| 流动性风险 | 中 | 小盘 ADR 流动性差 | 仅操作日均成交 > $10M |
| 公司行动 | 低 | 分红/拆股调整 | 自动监控公司公告 |

## 五、结论

**推荐优先级: 🟡 高（中概股 ADR）/ 🟢 中（发达市场 ADR）**

中概股 ADR 因中国市场做空限制和资本管制，存在全球最持久的 ADR 价差。这是真正意义上的"结构性套利"——不是技术竞争的问题，而是制度差异造成的。建议重点配置。

**预计开发周期**: 4-6 周
**预期年化收益**: 20-50%（中概股）/ 8-15%（发达市场）
**夏普比率**: 2.0-3.5
**最大容量**: $200M+

---

*下一篇: TRF-005 指数套利与期现套利*
