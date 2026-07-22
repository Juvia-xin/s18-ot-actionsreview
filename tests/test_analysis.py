import unittest
from datetime import datetime, timedelta

from analyzer.official_kol import analyze_official, analyze_kol
from analyzer.player_strategy import analyze_player, analyze_strategy
from config import Platform, PublisherType, ScrapedItem
from main import _dedupe_items


def item(title, author="作者", hours=0, followers=0, views=1000, publisher=PublisherType.PLAYER):
    stamp = datetime(2026, 7, 8, 10) + timedelta(hours=hours)
    return ScrapedItem(
        platform=Platform.BILIBILI, title=title, author=author, author_id=author,
        content=title, publish_time=str(int(stamp.timestamp())),
        url=f"https://www.bilibili.com/video/BV{abs(hash(title)) % 100000}/",
        interactions={"views": views, "likes": 100, "comments": 10, "shares": 5},
        publisher_type=publisher, author_followers=followers, work_views=views,
    )


class AnalysisContractTests(unittest.TestCase):
    def setUp(self):
        self.official = [
            item("诡影藏锋中式志怪首曝PV与实机演示", "诡影藏锋", publisher=PublisherType.OFFICIAL),
            item("中式微恐搜打撤实机展示", "诡影藏锋", hours=2, publisher=PublisherType.OFFICIAL),
        ]
        self.accounts = [
            item("吓哭了！这款中式微恐搜打撤到底如何", "测评作者", hours=3, followers=500000, views=200000),
            item("诡影藏锋玩法解析：搜索战斗撤离有没有搞头", "玩法作者", hours=5, followers=100000, views=80000),
        ]
        self.players = [item("中式志怪氛围不错，搜打撤玩法期待", "玩家", hours=8)]

    def test_bvid_dedupes_trailing_slash(self):
        duplicate = item("重复")
        duplicate.url = self.accounts[0].url.rstrip("/")
        self.assertEqual(1, len(_dedupe_items([self.accounts[0], duplicate])))

    def test_semantic_and_strategy_contract(self):
        official = analyze_official(self.official, "诡影藏锋")
        account = analyze_kol(self.accounts, self.official)
        player = analyze_player(self.players, [x["word"] for x in official["top_keywords"]])
        strategy = analyze_strategy(official, account, player)
        self.assertTrue(official["communication_propositions"])
        self.assertEqual("已对照产品属性", official["product_message_fit"]["status"])
        self.assertTrue(account["account_profiles"])
        self.assertTrue(account["speech_division"])
        self.assertEqual("ODCIE-2.1-business", strategy["framework_version"])
        self.assertTrue(strategy["communication_timeline"])
        self.assertTrue(strategy["executive_summary"])

    def test_empty_inputs_are_safe(self):
        official = analyze_official([], "未知")
        account = analyze_kol([])
        player = analyze_player([])
        strategy = analyze_strategy(official, account, player)
        self.assertEqual(0, official["count"])
        self.assertEqual("证据不足", strategy["evaluation"]["verdict"])


if __name__ == "__main__":
    unittest.main()
