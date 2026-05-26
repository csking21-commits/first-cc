# 零售批发套利与地理套利 — 可行性研究报告

**报告编号**: EC-002
**日期**: 2026-05-26
**研究员**: 阿康
**状态**: 可执行 ✅

---

## 第一部分: 零售批发套利

### 一、策略概述

利用 B2B 批发价与 B2C 零售价之间的价差套利。核心是找到能够在零售市场以大幅溢价销售的批发商品。

**两种模式**:
```
模式 A — 库存持有（Inventory Model）:
  批发采购 → 自有仓库 → 零售平台销售
  利润最高,但有库存风险

模式 B — 现货铺货（Virtual Inventory）:
  锁定批发商库存 → 同步到零售平台 → 接单后采购
  无库存风险,但利润较低(批发商分成)
```

### 二、数据扫描

| 批发源 | 零售平台 | 典型加价倍率 | 月均利润/品 | 风险 |
|--------|---------|------------|-----------|------|
| 1688 批发 | 淘宝零售 | 2-5x | ¥500-3000 | 低 |
| 义乌小商品 | Amazon US | 3-10x | $200-2000 | 中 |
| 广州服装 | Shopee 东南亚 | 2-5x | ¥1000-5000 | 中 |
| 深圳电子 | 独立站 | 2-8x | ¥2000-10000 | 高(售后多) |
| 白沟箱包 | Amazon JP | 3-8x | $300-3000 | 低 |
| 台州塑料 | 国内各平台 | 2-4x | ¥300-1500 | 低 |

### 三、选品量化模型

```python
class WholesaleArbScorer:
    def score_product(self, product) -> float:
        scores = {
            "margin": self.score_margin(product),           # 毛利率
            "demand": self.score_demand(product),           # 需求热度
            "competition": self.score_competition(product), # 竞争度(反比)
            "logistics": self.score_logistics(product),     # 物流友好度
            "quality_risk": self.score_quality(product),    # 质量风险(反比)
            "seasonality": self.score_seasonality(product), # 季节性风险(反比)
        }
        weights = [0.30, 0.25, 0.20, 0.10, 0.10, 0.05]
        return sum(s * w for s, w in zip(scores.values(), weights))
```

---

## 第二部分: 地理套利

### 一、策略概述

同一商品在不同国家/地区存在系统性价差。这些价差来源于是税收差异、品牌定价策略差异、汇率低估/高估、以及消费水平差异。

### 二、主要地理套利路线

#### 2.1 日→中套利（成熟路线）

```
品类: 奢侈品、药妆、手办、中古品
原因: 
  - 日元贬值(2024-2026 持续弱势)
  - 日本奢侈品定价全球最低之一
  - 日本中古品市场成熟(品相好、价格低)

路径: Mercari/雅虎拍卖/Rakuten → 闲鱼/淘宝
利润率: 30-200%
月容量: ¥100K-500K/人
进入壁垒: 需要日语能力 + 日本收货地址 + 转运渠道
```

#### 2.2 美→中套利

```
品类: Coach/MK 等轻奢、保健品、母婴用品
原因: 品牌在中国溢价定价 + 消费者对"美版正品"的信任溢价

路径: Nordstrom Rack/TJ Maxx/Costco → 天猫国际/闲鱼
利润率: 20-80%
月容量: $50K-200K
进入壁垒: 需要美国采购渠道
```

#### 2.3 中→东南亚/非洲套利

```
品类: 手机配件、小家电、建材
原因: 中国制造价格全球最低,东南亚/非洲缺乏供应链

路径: 1688 → Shopee/Lazada/Jumia
利润率: 50-300%
月容量: $30K-150K
进入壁垒: 需要当地仓库/合伙人
```

### 三、地理套利利润模型

```python
class GeoArbCalculator:
    def __init__(self):
        self.tariff_rates = {...}     # 各国关税
        self.shipping_rates = {...}   # 国际运费
        self.fx_rates = {...}         # 实时汇率
        self.platform_fees = {...}    # 各平台费率
    
    def calculate(self, product, source_country, target_country) -> GeoArbProfit:
        source_price = product.price_in(source_country)
        target_market_price = self.estimate_market_price(product, target_country)
        
        costs = {
            "product": source_price,
            "intl_shipping": self.estimate_shipping(product, source_country, target_country),
            "tariff": target_market_price * self.tariff_rates[target_country],
            "local_shipping": self.local_shipping_estimate(product, target_country),
            "platform_fee": target_market_price * self.platform_fees[target_country],
            "fx_cost": source_price * 0.005,  # 0.5% 换汇成本
        }
        
        net = target_market_price - sum(costs.values())
        return GeoArbProfit(
            net_profit=net,
            margin=net / target_market_price,
            annualized_roi=self.annualize(product, net),
            break_even_volume=self.break_even(costs, target_market_price),
        )
```

---

## 第三部分: 二手市场套利

### 一、策略

低价平台（闲鱼、Mercari、FB Marketplace）买入品相好的二手商品 → 翻新/清洁 → 在更高溢价的平台出售。

**推荐品类**:
- 二手奢侈品（包、表、首饰）
- 二手电子产品（iPhone、相机、游戏机）
- 二手乐器（吉他、键盘、效果器）
- 二手潮玩（Bearbrick、KAWS、限量球鞋）

### 二、利润特征

| 品类 | 买入价(低平台) | 卖出价(高平台) | 利润率 | 月周转 | 月利润 |
|------|-------------|-------------|--------|--------|--------|
| 二手 iPhone | ¥2000 | ¥2800 | 40% | 20台 | ¥16000 |
| 二手 LV 包 | ¥3000 | ¥5000 | 67% | 5个 | ¥10000 |
| 二手相机镜头 | ¥1500 | ¥2200 | 47% | 10个 | ¥7000 |
| 二手游戏机 | ¥800 | ¥1200 | 50% | 30台 | ¥12000 |

**自动化空间**:
- 自动监控低价平台新上架商品
- 图片识别成色/型号
- 自动发布到高价平台（含 AI 生成描述）
- 价格自动调整策略

---

## 第四部分: 风险与结论

### 风险矩阵（全电商策略）

| 风险 | 批发 | 地理套利 | 二手 | 对策 |
|------|------|---------|------|------|
| 库存积压 | 高 | 中 | 中 | 限时促销 + 动态定价 |
| 平台封号 | 中 | 中 | 高 | 多账号矩阵 |
| 关税/政策 | 低 | 高 | 低 | 合规化,注册进出口资质 |
| 假货风险 | 中 | 中 | 高 | 鉴定合作 + 品牌授权 |
| 退货 | 中 | 低 | 中 | 准确的描述 + 质检 |
| 汇率 | 低 | 高 | 低 | 对冲或多币种持有 |
| 物流损坏 | 低 | 中 | 中 | 保险 + 加固包装 |

### 结论

**电商套利总体推荐优先级: 🟡 高**

电商套利是公司收入多元化的重要补充。相比于金融套利的纯技术壁垒，电商套利需要供应链和运营能力，但利润率高、与技术套利策略低相关，有利于整体组合的稳定性。

**建议路线图**:
```
Phase 1: 1688→国内(低风险练手) → 测试系统
Phase 2: 1688→Amazon(规模放量) → 验证海外
Phase 3: 日→中(高利润地理套利) → 差异化壁垒
Phase 4: 二手奢侈品(最高利润率) → 品牌化运营
```

**预计总开发周期**: 8-12 周（全体系）
**预期年化收益**: 50-200%（组合）
**最大容量**: $3M-8M/月（需团队 10-15 人）

---

*电商领域调研结论: 3 大类策略（跨平台倒卖、批发零售、地理套利），总可配置月容量 $3M-8M，预期组合毛利率 30-80%。*
