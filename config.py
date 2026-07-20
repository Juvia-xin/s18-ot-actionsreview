import re
from urllib.parse import urlparse, parse_qs, unquote
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

class PublisherType(str, Enum):
    OFFICIAL = "official"
    KOL_CONFIRMED = "kol_confirmed"    # L1硬信号命中 → 确认授意KOL
    KOL_SUSPECTED = "kol_suspected"    # L2软信号命中 → 疑似水下KOL
    PLAYER = "player"

class Platform(str, Enum):
    BILIBILI = "bilibili"
    DOUYIN = "douyin"
    WEIBO = "weibo"
    XIAOHONGSHU = "xiaohongshu"

class AnalysisDimension(str, Enum):
    OFFICIAL = "official"
    KOL = "kol"
    PLAYER = "player"
    STRATEGY = "strategy"

class KOLConfidence(str, Enum):
    CONFIRMED = "confirmed"     # L1 硬信号
    SUSPECTED = "suspected"     # L2 软信号 → 水下KOL

@dataclass
class ScrapedItem:
    platform: Platform
    title: str
    author: str
    author_id: str
    content: str
    publish_time: str
    url: str
    interactions: dict = field(default_factory=dict)  # {likes, comments, shares, views}
    publisher_type: PublisherType = PublisherType.PLAYER
    kol_signals: List[str] = field(default_factory=list)
    kol_confidence: str = ""               # confirmed / suspected / ""
    author_followers: int = 0              # 作者粉丝量
    work_views: int = 0                    # 该作品播放/阅读量

# L1硬信号关键词
KOL_SIGNAL_KEYWORDS = [
    "合作", "商单", "品牌邀约", "品牌合作", "推广",
    "感谢邀请", "邀请体验", "抢先体验",
    "广告", "品牌方", "合作内容",
]

# 官方号名称匹配关键词
OFFICIAL_NAME_PATTERNS = [
    "官方", "official",
]

PLATFORM_CONFIG = {
    Platform.BILIBILI: {
        "name": "B站",
        "base_url": "https://api.bilibili.com",
        "search_url": "https://api.bilibili.com/x/web-interface/search/type",
        "tag_url": "https://api.bilibili.com/x/tag/archive/tag",
        "coop_mark": "合作",  # B站商业合作标识
    },
    Platform.DOUYIN: {
        "name": "抖音",
        "base_url": "https://www.douyin.com",
        "search_url": "https://www.douyin.com/aweme/v1/web/search/item/",
        "tag_url": "https://www.douyin.com/aweme/v1/web/challenge/detail/",
        "coop_mark": "品牌商单",
    },
}

ANALYSIS_CONFIG = {
    "kol_message_similarity_threshold": 0.6,
    "time_sync_window_hours": 24,
    "top_n_keywords": 20,
    # 水下KOL检测阈值 (放宽到原标准的80%)
    "underwater_kol_min_followers": 80000,    # 粉丝数下限 (8万)
    "underwater_kol_min_views": 40000,         # 单条播放量下限 (4万)
    "underwater_kol_msg_overlap": 0.4,         # 与官方信息点重合度阈值
    "underwater_kol_sync_count": 2,            # 同一时间窗口内疑似账号数量下限
}

# O模式官方号检测: 仅需作者名含"官方"即可，不强制与game_name匹配
OFFICIAL_LOOSE_PATTERNS = ["官方", "official"]

# 竞品官号 B站 mid 映射 (来源: 竞品官号整理 URL.md)
# key: 产品名, value: B站用户 mid 列表
OFFICIAL_BILIBILI_MIDS: dict = {
    "诡影藏锋": ["3690991334721698"],
    "灰境行者": ["1797973880"],
    "七日世界": ["3493290997451047"],
    "弧光猎人": ["3546964469746014"],
    "三角洲行动": ["3494376565115651"],
    "暗区突围": ["1915056903"],
    "和平精英": ["434786180"],
    "萤火突击": ["1796740524"],
    "荒野行动": ["267655164"],
}


def parse_phase_tag(raw: str) -> Tuple[str, Optional[str], Optional[str]]:
    """解析 phase_tag 输入，识别链接并提取关键信息

    返回: (search_keyword, topic_id, topic_name)
    - 普通 tag: ('#逆水寒首曝', None, None)
    - B站话题链接: ('诡影藏锋首曝', '1343532', '诡影藏锋首曝')
    """
    raw = raw.strip()

    # 1. 尝试匹配 B站话题链接
    m = re.search(r'bilibili\.com/v/topic/detail\?.*?topic_id=(\d+)', raw)
    if m:
        topic_id = m.group(1)
        parsed = urlparse(raw)
        qs = parse_qs(parsed.query)
        topic_name_raw = qs.get('topic_name', [''])[0]
        topic_name = unquote(topic_name_raw)
        return (topic_name or topic_id, topic_id, topic_name or None)

    # 2. 匹配 B站视频/空间链接
    if 'bilibili.com' in raw:
        keyword_match = re.search(r'topic_name=([^&]+)', raw)
        if keyword_match:
            kw = unquote(keyword_match.group(1))
            return (kw, None, kw)
        bid_match = re.search(r'bilibili\.com/video/(BV[\w]+)', raw)
        if bid_match:
            return (bid_match.group(1), None, None)

    # 3. 普通 tag: 去掉 # 前缀作为搜索词
    return (raw.lstrip("#").strip(), None, None)
