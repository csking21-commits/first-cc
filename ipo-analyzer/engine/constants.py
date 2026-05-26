# Sector tiers: 1 = hottest, 5 = least attractive
SECTOR_TIERS = {
    # Tier 1 — market darlings
    "人工智能": 1, "AI": 1, "半导体": 1, "芯片": 1, "大模型": 1,
    "生物科技": 1, "生物医药": 1, "创新药": 1, "CXO": 1, "基因编辑": 1,
    "SaaS": 1, "云计算": 1, "机器人": 1, "自动驾驶": 1, "量子计算": 1,
    "元宇宙": 1, "Web3": 1, "区块链": 1,
    # Tier 2 — strong interest
    "新能源": 2, "新能源汽车": 2, "光伏": 2, "储能": 2, "锂电池": 2,
    "消费": 2, "消费品牌": 2, "餐饮": 2, "新零售": 2, "潮玩": 2,
    "高端制造": 2, "医疗器械": 2, "精密制造": 2,
    "电竞": 2, "游戏": 2, "直播": 2, "短视频": 2,
    # Tier 3 — moderate
    "金融": 3, "保险": 3, "银行": 3, "券商": 3,
    "房地产": 3, "物业管理": 3, "建筑": 3, "建材": 3,
    "传统制造": 3, "化工": 3, "钢铁": 3, "纺织": 3,
    "教育": 3, "医疗服務": 3, "环保": 3,
    # Tier 4 — weak
    "矿业": 4, "农业": 4, "公用事业": 4, "物流": 4, "航运": 4,
    "纸业": 4, "印刷": 4, "包装": 4,
    # Tier 5 — avoid
    "SPAC": 5, "壳": 5, "投资公司": 5, "综合企业": 5,
}

SECTOR_SCORES = {1: (85, 100), 2: (65, 84), 3: (45, 64), 4: (25, 44), 5: (0, 24)}


# Underwriter tiers (HK market)
def _u(name, tier):
    return (name, tier)


UNDERWRITER_TIERS = {}
for _name in ["CICC", "中金", "中金公司", "Goldman Sachs", "高盛", "Goldman",
              "Morgan Stanley", "摩根士丹利", "大摩", "J.P. Morgan", "摩根大通",
              "小摩", "UBS", "瑞银", "Credit Suisse", "瑞信", "花旗", "Citi",
              "美林", "BofA", "Deutsche Bank", "德意志", "汇丰", "HSBC"]:
    UNDERWRITER_TIERS[_name] = 1

for _name in ["中信证券", "中信", "CITIC", "海通国际", "海通", "Haitong",
              "华泰", "华泰国际", "HTSC", "招银国际", "CMBI", "建银国际", "CCBI",
              "农银国际", "ABCI", "中银国际", "BOCI", "工银国际", "ICBCI",
              "交银国际", "BOCOM", "国信证券", "国信"]:
    UNDERWRITER_TIERS[_name] = 2

for _name in ["国泰君安", "国泰君安国际", "Guotai Junan", "光大证券", "光大",
              "Everbright", "申万宏源", "申万", "兴业证券", "兴业", "广发证券",
              "广发", "招商证券", "招商国际", "东方证券", "东方", "平安证券",
              "平安", "中信建投", "中信建投国际"]:
    UNDERWRITER_TIERS[_name] = 3

UNDERWRITER_TIER_SCORES = {1: (88, 100), 2: (70, 87), 3: (50, 69), 4: (25, 49), 5: (0, 24)}


# Cornerstone investor tiers
CORNERSTONE_TIERS = {
    # Tier 1 — sovereign / top global
    "社保基金": 1, "全国社保基金": 1, "淡马锡": 1, "Temasek": 1,
    "GIC": 1, "新加坡政府投资": 1, "中投": 1, "CIC": 1,
    "卡塔尔投资局": 1, "QIA": 1, "阿布扎比投资局": 1, "ADIA": 1,
    "挪威主权基金": 1, "NBIM": 1,
    # Tier 2 — top PE/VC / strategic
    "红杉": 2, "Sequoia": 2, "高瓴": 2, "Hillhouse": 2,
    "软银": 2, "SoftBank": 2, "腾讯": 2, "Tencent": 2,
    "阿里巴巴": 2, "Alibaba": 2, "字节跳动": 2, "ByteDance": 2,
    "美团": 2, "Meituan": 2, "小米": 2, "Xiaomi": 2,
    "厚朴": 2, "Hopu": 2, "博裕": 2, "Boyu": 2,
    "春华": 2, "Primavera": 2, "鼎晖": 2, "CDH": 2,
    "CPPIB": 2, "加拿大养老": 2,
    # Tier 3 — industry strategic
    "宁德时代": 3, "CATL": 3, "比亚迪": 3, "BYD": 3,
    "药明": 3, "WuXi": 3, "百济神州": 3, "BeiGene": 3,
    # Tier 4 — general institutional
    "富达": 4, "Fidelity": 4, "贝莱德": 4, "BlackRock": 4,
    "施罗德": 4, "Schroders": 4, "景顺": 4, "Invesco": 4,
    "华夏基金": 4, "易方达": 4, "嘉实": 4,
}

CORNERSTONE_TIER_SCORES = {1: 100, 2: 85, 3: 70, 4: 50, 5: 20}


# Industry P/E benchmarks (trailing, HK market 2024-2025)
INDUSTRY_PE_BENCHMARKS = {
    "生物科技": 35, "生物医药": 35, "创新药": 40, "CXO": 30, "医疗器械": 28,
    "人工智能": 45, "AI": 45, "SaaS": 40, "云计算": 40, "半导体": 30, "机器人": 50,
    "新能源": 20, "新能源汽车": 25, "光伏": 12, "储能": 22, "锂电池": 18,
    "消费": 22, "消费品牌": 25, "餐饮": 20, "新零售": 18, "潮玩": 30,
    "金融": 8, "保险": 10, "银行": 6, "券商": 12,
    "房地产": 5, "物业管理": 10, "建筑": 8,
    "高端制造": 22, "传统制造": 12, "化工": 10, "钢铁": 7,
    "游戏": 15, "电竞": 15, "直播": 12, "短视频": 18,
    "教育": 15, "医疗服務": 20, "物流": 10, "航运": 6,
    "环保": 10, "公用事业": 8, "矿业": 8, "农业": 8,
}

DEFAULT_PE_BENCHMARK = 15


# Use of proceeds evaluation
PROCEEDS_POSITIVE_KEYWORDS = [
    "研发", "R&D", "扩张", "拓展", "扩大", "新产品", "技术", "创新",
    "市场推广", "品牌", "数字化", "升级", "产能", "收购",
]
PROCEEDS_NEGATIVE_KEYWORDS = [
    "偿债", "还债", "债务", "借款", "还贷", "贷款",
    "一般公司用途", "营运资金", "补充流动",
]
