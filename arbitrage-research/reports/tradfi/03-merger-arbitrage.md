# 并购套利 — 可行性研究报告

**报告编号**: TRF-003
**日期**: 2026-05-26
**研究员**: 阿康
**状态**: 可执行 ✅（事件驱动，非持续运行）

---

## 一、策略概述

并购套利（Merger Arbitrage / Risk Arb）是事件驱动策略的经典代表。当 A 公司宣布收购 B 公司时，B 公司股价通常会上涨但低于收购价，差价反映市场对交易完成的不确定性。

**标准操作**:
```
现金收购: 买入目标公司股票 → 持有至收购完成 → 以收购价兑现
换股收购: 买入目标公司 + 做空收购方按换股比例 → 锁定换股价差
```

**利润来源**:
```
价差(Spread) = 收购价 - 当前市价
年化收益 = 价差 / 当前市价 / 预计完成时间(年)
```

## 二、市场扫描

### 2.1 全球并购市场（2025-2026）

| 市场 | 年交易量 | 平均价差 | 年化收益 | 失败率 |
|------|---------|---------|---------|--------|
| 美股 | $1.5T | 2-10% | 8-25% | 5-8% |
| A 股 | ¥2T | 1-5% | 5-20% | 10-15% |
| 港股 | HKD 300B | 3-15% | 10-30% | 8-12% |
| 欧股 | EUR 500B | 2-8% | 6-20% | 5-10% |

### 2.2 机会筛选框架

**评估维度**:

| 维度 | 加分项 | 减分项 |
|------|--------|--------|
| 收购方性质 | 战略收购方 > 财务/PE | 壳公司收购 |
| 融资方式 | 全现金 > 现金融资已到位 > 换股 | 需外部融资 |
| 监管风险 | 无行业集中度问题 | 需要反垄断审查 |
| 股东支持 | 目标公司董事会推荐 | 股东反对 |
| 分手费 | 有高额反向分手费 | 无分手费保护 |
| 竞争对手 | 无 | 有其他竞购方 |
| 跨境因素 | 纯境内 | 需 CFIUS/外资审查 |

### 2.3 当前市场机会（示例筛选）

```
筛选条件:
  - 已宣布收购/合并
  - 目标公司市值 > $500M（流动性）
  - 预计完成时间 < 12 个月
  - 年化价差 > 8%
  - 交易确定性 > 70%（主观判断）

典型机会（需实时从 Bloomberg/Reuters 提取）:
  价差 3% / 预计 3 个月完成 → 年化 12%
  价差 8% / 预计 6 个月完成 → 年化 16%
  价差 15% / 预计 2 个月完成 → 年化 90%（高风险）
```

## 三、技术框架

### 3.1 事件监控系统

```python
MERGER_MONITORING_SOURCES = {
    "news": ["Bloomberg", "Reuters", "WSJ"],
    "filings": ["SEC EDGAR", "HKEX", "CSRC"],
    "alerts": ["Dealogic", "Mergermarket"],
    "social": ["Twitter/X $M&A tags", "Reddit r/SecurityAnalysis"],
    "screens": ["Bloomberg MA<GO>", "Capital IQ"],
}
```

### 3.2 头寸构建

```python
class MergerArbPosition:
    def __init__(self, deal: MergerDeal):
        self.spread = deal.offer_price / deal.current_price - 1
        self.annualized_return = self.spread / deal.expected_months * 12
        self.prob_success = self.estimate_probability(deal)
        self.expected_value = (
            self.prob_success * self.spread 
            - (1 - self.prob_success) * self.break_loss
        )
        self.kelly_size = self.kelly_fraction(deal)
    
    def estimate_probability(self, deal) -> float:
        """综合考虑监管、融资、股东等维度"""
        scores = {
            "antitrust_risk": self.score_antitrust(deal),
            "financing_risk": self.score_financing(deal),
            "shareholder_support": self.score_shareholders(deal),
            "political_risk": self.score_politics(deal),
            "timing_risk": self.score_timing(deal),
        }
        return weighted_average(scores)
```

### 3.3 关键参数

```python
MIN_ANNUALIZED_SPREAD = 0.08   # 最小年化价差 8%
MAX_SINGLE_DEAL_PCT = 0.10     # 单笔交易最大资金比例
MAX_SECTOR_CONCENTRATION = 0.30 # 同行业最大集中度
MIN_MARKET_CAP = 500_000_000   # 目标公司最低市值
MAX_COMPLETION_MONTHS = 12     # 最长等待时间
BREAK_LOSS_ESTIMATE = 0.20     # 交易破裂预估跌幅 20%
```

## 四、风险矩阵

| 风险 | 级别 | 描述 | 对策 |
|------|------|------|------|
| **交易破裂** | **高** | 收购被否/撤回,股价暴跌 | 分散 20+笔交易,严格单笔上限 |
| 监管否决 | 中 | 反垄断/CFIUS 否决 | 避开有明确监管风险的交易 |
| 融资失败 | 中 | 收购方无法融资 | 仅参与融资已确认到位的交易 |
| 竞购干扰 | 中 | 新买家推高成本但可能不成交 | 溢价合理时可留,追高则退 |
| 时间延长 | 低 | 审批拖延,年化收益下降 | 选有明确时间表的交易 |
| 信息不对称 | 低 | 内幕信息泄露的对手盘 | 依赖公开信息,不追内幕交易迹象 |

## 五、结论

**推荐优先级: 🟡 高（确定性交易）/ 🟢 中（整体策略）**

并购套利是经典的事件驱动策略,但需要持续的人工判断和法律/监管分析。建议建立"系统筛选 + 人工复核"的混合流程。不是持续运行的策略，而是一单一单做的事件驱动型策略。

**预计开发周期**: 3-4 周（事件监控 + 价差追踪系统）
**预期年化收益**: 10-25%（取决于风险偏好）
**夏普比率**: 1.5-2.5
**最大容量**: $100M+（分散于 20-30 笔交易）

---

*下一篇: TRF-004 ADR 与跨境套利*
