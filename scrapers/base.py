from abc import ABC, abstractmethod
from typing import List, Dict, Optional
from config import (
    ScrapedItem, PublisherType, KOLConfidence,
    KOL_SIGNAL_KEYWORDS, OFFICIAL_NAME_PATTERNS, ANALYSIS_CONFIG,
)


class KOLClassifier:
    """两级KOL判定：
    L1 硬信号 → 确认授意KOL
    L2 软信号 → 疑似水下KOL（无商单标识但行为模式匹配）
    """

    def classify_l1(self, item: ScrapedItem) -> List[str]:
        """L1硬信号检查，返回命中的信号列表"""
        signals = []
        if self._has_coop_mark(item):
            signals.append("平台商业合作标识")
        if self._has_sponsor_text(item.content) or self._has_sponsor_text(item.title):
            signals.append("内容含商单声明关键词")
        if self._is_official_interacted(item):
            signals.append("官方号互动")
        return signals

    def classify_l2(
        self,
        item: ScrapedItem,
        official_items: List[ScrapedItem],
    ) -> List[str]:
        """L2软信号检查：高粉账号 + 与官方同步节奏 + 信息点高度重合"""
        signals = []

        cfg = ANALYSIS_CONFIG

        # 信号1: 高粉丝量
        if item.author_followers >= cfg["underwater_kol_min_followers"]:
            signals.append(f'高粉账号({item.author_followers}粉)')

        # 信号2: 作品高播放量
        if item.work_views >= cfg["underwater_kol_min_views"]:
            signals.append(f'爆款作品({item.work_views}播放)')

        # 信号3: 发布时间与官方节点同步
        if official_items and self._is_time_synced(item, official_items, cfg["time_sync_window_hours"]):
            signals.append("与官方发布节奏同步")

        # 信号4: 话术与官方信息点高度重合（需要分词对比）
        if official_items and self._has_message_overlap(item, official_items, cfg["underwater_kol_msg_overlap"]):
            signals.append("话术与官方高度重合")

        # 需同时满足 >=3 项软信号才标为疑似水下KOL
        if len(signals) >= 3:
            return signals
        return []

    def _has_coop_mark(self, item: ScrapedItem) -> bool:
        return item.interactions.get("coop_mark", False)

    def _has_sponsor_text(self, text: str) -> bool:
        return any(kw in text for kw in KOL_SIGNAL_KEYWORDS)

    def _is_official_interacted(self, item: ScrapedItem) -> bool:
        return item.interactions.get("official_interaction", False)

    def _is_time_synced(
        self,
        item: ScrapedItem,
        official_items: List[ScrapedItem],
        window_hours: int,
    ) -> bool:
        """检查是否在官方任一条内容的发布窗口内"""
        if not item.publish_time:
            return False
        try:
            item_ts = float(item.publish_time)
            for o in official_items:
                o_ts = float(o.publish_time)
                diff_hours = abs(item_ts - o_ts) / 3600
                if diff_hours <= window_hours:
                    return True
        except (ValueError, TypeError):
            pass
        return False

    def _has_message_overlap(
        self,
        item: ScrapedItem,
        official_items: List[ScrapedItem],
        threshold: float,
    ) -> bool:
        """简易关键词重合度检测"""
        from analyzer.official_kol import _tokenize, _extract_top_keywords

        official_texts = [o.title + o.content for o in official_items]
        official_kw = {kw["word"] for kw in _extract_top_keywords(official_texts, 15)}

        item_words = set(_tokenize(item.title + item.content))
        if not item_words:
            return False

        overlap = len(item_words & official_kw)
        ratio = overlap / len(official_kw) if official_kw else 0
        return ratio >= threshold

    @staticmethod
    def is_official_account(author_name: str, game_name: str, author_id: str = "") -> bool:
        """严格模式：作者名匹配 或 官方mid匹配"""
        # 1. 已知官号 mid 精确匹配（最可靠）
        if author_id:
            from config import OFFICIAL_BILIBILI_MIDS
            known_mids = OFFICIAL_BILIBILI_MIDS.get(game_name, [])
            if author_id in known_mids:
                return True
        # 2. 作者名就是游戏名本身（如"诡影藏锋"）
        name_lower = author_name.lower()
        gn_lower = game_name.lower()
        if name_lower == gn_lower:
            return True
        # 3. 作者名含官方标识 且 含游戏名
        if any(p in name_lower for p in OFFICIAL_NAME_PATTERNS) and gn_lower in name_lower:
            return True
        return False

    @staticmethod
    def is_official_loose(author_name: str) -> bool:
        """宽松模式：仅检查是否含官方标识（不强制匹配游戏名）"""
        from config import OFFICIAL_LOOSE_PATTERNS
        name_lower = author_name.lower()
        return any(p in name_lower for p in OFFICIAL_LOOSE_PATTERNS)

    @staticmethod
    def is_official_smart(item) -> bool:
        """智能判断官方号：名称含"官方" OR 粉丝>100万且视频含游戏名"""
        if KOLClassifier.is_official_loose(item.author):
            return True
        if item.author_followers >= 1000000 and item.author_followers < 50000000:
            if item.title and len(item.title) > 5:
                return True
        return False


class BaseScraper(ABC):

    def __init__(self):
        self.classifier = KOLClassifier()
        self.platform_name: str = ""
        self.game_name: str = ""

    @abstractmethod
    async def search_by_tag(self, tag: str, max_items: int = 200) -> List[ScrapedItem]:
        ...

    @abstractmethod
    async def search_by_keyword(self, keyword: str, max_items: int = 100) -> List[ScrapedItem]:
        ...

    def annotate(self, items: List[ScrapedItem], official_items: List[ScrapedItem] = None) -> List[ScrapedItem]:
        """两级标注：官方号 → L1确认KOL → L2疑似水下KOL → 玩家"""
        for item in items:
            if KOLClassifier.is_official_account(item.author, self.game_name, item.author_id):
                item.publisher_type = PublisherType.OFFICIAL
                continue

            l1_signals = self.classifier.classify_l1(item)
            if l1_signals:
                item.publisher_type = PublisherType.KOL_CONFIRMED
                item.kol_signals = l1_signals
                item.kol_confidence = KOLConfidence.CONFIRMED
                continue

            l2_signals = self.classifier.classify_l2(item, official_items or [])
            if l2_signals:
                item.publisher_type = PublisherType.KOL_SUSPECTED
                item.kol_signals = l2_signals
                item.kol_confidence = KOLConfidence.SUSPECTED
                continue

            # 默认玩家
            item.publisher_type = PublisherType.PLAYER

        return items

    def is_official_account(self, author_name: str) -> bool:
        return KOLClassifier.is_official_account(author_name, self.game_name)

    def split_by_publisher(self, items: List[ScrapedItem]) -> Dict[PublisherType, List[ScrapedItem]]:
        result: Dict[PublisherType, List[ScrapedItem]] = {
            PublisherType.OFFICIAL: [],
            PublisherType.KOL_CONFIRMED: [],
            PublisherType.KOL_SUSPECTED: [],
            PublisherType.PLAYER: [],
        }
        for item in items:
            if item.publisher_type in result:
                result[item.publisher_type].append(item)
            else:
                result[PublisherType.PLAYER].append(item)
        return result
