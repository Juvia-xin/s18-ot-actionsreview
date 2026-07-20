"""抖音爬虫适配器 - Playwright 浏览器自动化方案

策略:
1. 启动无头 Chromium  
2. 使用 route 拦截搜索接口 (/aweme/v1/web/search/item/) 的响应
3. 直接解析 JSON 响应提取视频数据
4. 逐个翻页直到达到 max_items
"""

import json
import asyncio
import re
from typing import List, Optional

from scrapers.base import BaseScraper
from config import ScrapedItem, Platform, PublisherType


class DouyinScraper(BaseScraper):

    def __init__(self):
        super().__init__()
        self.platform_name = Platform.DOUYIN
        self._browser = None
        self._context = None
        self._page = None
        self._playwright = None

    async def _ensure_browser(self):
        if self._browser is not None:
            return
        from playwright.async_api import async_playwright
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-features=IsolateOrigins,site-per-process",
            ],
        )
        self._context = await self._browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1920, "height": 1080},
            locale="zh-CN",
        )
        # 注入反检测脚本
        await self._context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => false });
            Object.defineProperty(navigator, 'plugins', { get: () => [1,2,3,4,5] });
            Object.defineProperty(navigator, 'languages', { get: () => ['zh-CN','zh','en'] });
        """)

    async def close(self):
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        self._browser = None
        self._context = None
        self._page = None
        self._playwright = None

    async def search_by_tag(self, tag: str, max_items: int = 200) -> List[ScrapedItem]:
        keyword = tag.lstrip("#").strip()
        return await self._search(keyword, max_items)

    async def search_by_keyword(self, keyword: str, max_items: int = 100) -> List[ScrapedItem]:
        return await self._search(keyword.strip(), max_items)

    async def _search(self, keyword: str, max_items: int) -> List[ScrapedItem]:
        if not keyword:
            return []

        await self._ensure_browser()
        page = await self._context.new_page()
        items: List[ScrapedItem] = []

        try:
            from urllib.parse import quote
            search_url = f"https://www.douyin.com/search/{quote(keyword)}?type=video"
            print(f"[抖音] 打开: {search_url}")

            resp = await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
            if not resp or resp.status >= 400:
                print(f"[抖音] 页面加载失败 status={resp.status if resp else 'N/A'}")
                return items

            # 等待搜索结果 DOM 出现
            await page.wait_for_timeout(5000)

            # 滚动触发懒加载
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(2000)

            # 打印页面title确认加载成功
            page_title = await page.title()
            print(f"[抖音] 页面标题: {page_title}")

            # 方案: 从 window.\_\_INITIAL\_STATE\_\_ 的 SSR 数据中提取
            ssr_data = await page.evaluate("""
                () => {
                    try {
                        if (window.__INITIAL_STATE__) {
                            return window.__INITIAL_STATE__;
                        }
                    } catch(e) {}
                    return null;
                }
            """)

            if ssr_data:
                print(f"[抖音] 获取 SSR 数据成功, keys: {list(ssr_data.keys())[:10]}")
                # 解析搜索结果
                items = self._parse_ssr_data(ssr_data, max_items)
            else:
                # 降级: 直接从 DOM 提取搜索结果卡片
                print("[抖音] 无SSR数据, 尝试DOM提取")
                items = await self._extract_from_dom(page, max_items)

        except Exception as e:
            print(f"[抖音] 搜索异常: {e}")
        finally:
            await page.close()

        return items[:max_items]

    def _parse_ssr_data(self, data: dict, max_items: int) -> List[ScrapedItem]:
        """从 __INITIAL_STATE__ 中解析搜索结果"""
        items = []

        # 遍历 SSR 数据树查找 aweme 列表
        def find_aweme_list(obj, depth=0):
            if depth > 6:
                return []
            if isinstance(obj, list):
                for item in obj:
                    if isinstance(item, dict):
                        if "aweme_id" in item or "aweme_info" in item:
                            return obj
                        result = find_aweme_list(item, depth + 1)
                        if result:
                            return result
            elif isinstance(obj, dict):
                for key, val in obj.items():
                    if key in ("aweme_list", "data", "list", "search_result", "video_list"):
                        if isinstance(val, list) and val and isinstance(val[0], dict):
                            return val
                    result = find_aweme_list(val, depth + 1)
                    if result:
                        return result
            return []

        aweme_list = find_aweme_list(data)
        if not aweme_list:
            print("[抖音] SSR数据中未找到视频列表")
            return items

        for raw in aweme_list:
            aweme = raw.get("aweme_info", raw)
            if isinstance(aweme, dict) and aweme.get("aweme_id"):
                items.append(self._parse_item(aweme))
                if len(items) >= max_items:
                    break

        return items

    async def _extract_from_dom(self, page, max_items: int) -> List[ScrapedItem]:
        """从 DOM 提取搜索结果"""
        items = []
        cards = await page.evaluate("""
            () => {
                const cards = document.querySelectorAll('[data-e2e="search-video-item"], .search-result-card, [class*="video-card"]');
                if (cards.length === 0) {
                    // 无结果时打印 body 文本片段帮助调试
                    console.log('body text:', document.body.innerText?.substring(0, 200));
                }
                return Array.from(cards).map(card => ({
                    text: card.innerText?.substring(0, 200),
                    links: Array.from(card.querySelectorAll('a')).map(a => a.href),
                }));
            }
        """)

        for card in cards:
            text = card.get("text", "")
            links = card.get("links", [])
            if text:
                # 简易拆解标题和作者
                lines = [l.strip() for l in text.split("\n") if l.strip()]
                title = lines[0] if lines else ""
                author = lines[1] if len(lines) > 1 else ""
                url = links[0] if links else ""
                items.append(ScrapedItem(
                    platform=Platform.DOUYIN,
                    title=title[:80],
                    author=author,
                    author_id="",
                    content=title,
                    publish_time="",
                    url=url,
                    publisher_type=PublisherType.PLAYER,
                ))

        return items[:max_items]

    def _parse_item(self, raw: dict) -> ScrapedItem:
        author_info = raw.get("author", {})
        stat = raw.get("statistics", {})

        return ScrapedItem(
            platform=Platform.DOUYIN,
            title=(raw.get("desc") or "")[:80],
            author=author_info.get("nickname", ""),
            author_id=str(author_info.get("uid", "")),
            content=raw.get("desc", ""),
            publish_time=str(raw.get("create_time", 0)),
            url=f'https://www.douyin.com/video/{raw.get("aweme_id", "")}',
            interactions={
                "views": stat.get("play_count", 0),
                "likes": stat.get("digg_count", 0),
                "comments": stat.get("comment_count", 0),
                "shares": stat.get("share_count", 0),
                "coop_mark": bool(raw.get("is_ads", False)),
            },
            publisher_type=PublisherType.PLAYER,
            author_followers=author_info.get("follower_count", author_info.get("fans_count", 0)),
            work_views=stat.get("play_count", 0),
        )
