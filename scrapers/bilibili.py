"""B站爬虫适配器 - 真实API实现

依赖:
- 搜索接口需要 WBI 签名 (w_rid + wts)
- 需要 buvid3 cookie (从 nav / 首页 获取)
- 粉丝数需二次调用 relation/stat 接口
"""

import time
import hashlib
import urllib.parse
import asyncio
import re
from functools import reduce
from typing import List, Dict, Optional

import httpx

from scrapers.base import BaseScraper
from config import ScrapedItem, Platform, PublisherType


# WBI 混淆密钥重排表
_MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
    36, 20, 34, 44, 52,
]

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


class BilibiliScraper(BaseScraper):

    def __init__(self):
        super().__init__()
        self.platform_name = Platform.BILIBILI
        self._client: Optional[httpx.AsyncClient] = None
        self._wbi_keys: Optional[tuple] = None
        self._follower_cache: Dict[str, int] = {}

    # ---------- 基础设施 ----------

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                headers={
                    "User-Agent": _USER_AGENT,
                    "Referer": "https://www.bilibili.com/",
                },
                timeout=15.0,
                follow_redirects=True,
            )
            # 访问首页以获取 buvid3 等 cookie
            try:
                await self._client.get("https://www.bilibili.com/")
            except Exception:
                pass
        return self._client

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

    # ---------- WBI 签名 ----------

    async def _get_wbi_keys(self) -> tuple:
        if self._wbi_keys:
            return self._wbi_keys
        client = await self._get_client()
        resp = await client.get("https://api.bilibili.com/x/web-interface/nav")
        data = resp.json()
        wbi = data.get("data", {}).get("wbi_img", {})
        img_url = wbi.get("img_url", "")
        sub_url = wbi.get("sub_url", "")
        img_key = img_url.rsplit("/", 1)[-1].split(".")[0] if img_url else ""
        sub_key = sub_url.rsplit("/", 1)[-1].split(".")[0] if sub_url else ""
        self._wbi_keys = (img_key, sub_key)
        return self._wbi_keys

    @staticmethod
    def _get_mixin_key(orig: str) -> str:
        return reduce(lambda s, i: s + orig[i], _MIXIN_KEY_ENC_TAB, "")[:32]

    async def _wbi_sign(self, params: dict) -> dict:
        img_key, sub_key = await self._get_wbi_keys()
        mixin_key = self._get_mixin_key(img_key + sub_key)
        params = dict(params)
        params["wts"] = int(time.time())
        params = {k: params[k] for k in sorted(params)}
        # 过滤特殊字符
        params = {
            k: "".join(c for c in str(v) if c not in "!'()*")
            for k, v in params.items()
        }
        query = urllib.parse.urlencode(params)
        w_rid = hashlib.md5((query + mixin_key).encode()).hexdigest()
        params["w_rid"] = w_rid
        return params

    # ---------- 搜索 ----------

    async def search_by_tag(self, tag: str, max_items: int = 200) -> List[ScrapedItem]:
        """按话题/tag搜索。支持链接、tag、关键词"""
        from config import parse_phase_tag
        keyword, topic_id, topic_name = parse_phase_tag(tag)
        if topic_name:
            items = await self._search(topic_name, max_items)
            if items:
                print(f"[B站] 话题搜索 '{topic_name}' → {len(items)} 条")
                return items
        return await self._search(keyword, max_items)

    async def search_by_keyword(self, keyword: str, max_items: int = 100) -> List[ScrapedItem]:
        from config import parse_phase_tag
        kw, _, _ = parse_phase_tag(keyword)
        return await self._search(kw.strip(), max_items)

    async def _search(self, keyword: str, max_items: int) -> List[ScrapedItem]:
        if not keyword:
            return []
        client = await self._get_client()
        items: List[ScrapedItem] = []
        page = 1
        per_page = 20

        while len(items) < max_items and page <= 10:
            params = await self._wbi_sign({
                "search_type": "video",
                "keyword": keyword,
                "page": page,
                "page_size": per_page,
            })
            try:
                resp = await client.get(
                    "https://api.bilibili.com/x/web-interface/wbi/search/type",
                    params=params,
                )
                data = resp.json()
            except Exception as e:
                print(f"[B站] 搜索请求失败 page={page}: {e}")
                break

            if data.get("code") != 0:
                print(f"[B站] 搜索返回错误 code={data.get('code')} msg={data.get('message')}")
                break

            results = data.get("data", {}).get("result", []) or []
            if not results:
                break

            for raw in results:
                items.append(self._parse_search_item(raw))

            page += 1
            await asyncio.sleep(0.5)  # 频控

        items = items[:max_items]
        await self._enrich_followers(items)
        return items

    async def _enrich_followers(self, items: List[ScrapedItem], concurrency: int = 5):
        """为每个作者补充粉丝数 (relation/stat 接口)"""
        client = await self._get_client()
        sem = asyncio.Semaphore(concurrency)
        fetched = 0
        skipped = 0

        async def fetch(item: ScrapedItem):
            nonlocal fetched, skipped
            mid = item.author_id
            if not mid or mid == "0":
                skipped += 1
                return
            if mid in self._follower_cache:
                item.author_followers = self._follower_cache[mid]
                fetched += 1
                return
            async with sem:
                try:
                    resp = await client.get(
                        "https://api.bilibili.com/x/relation/stat",
                        params={"vmid": mid},
                    )
                    d = resp.json()
                    if d.get("code") == 0:
                        followers = d.get("data", {}).get("follower", 0)
                        self._follower_cache[mid] = followers
                        item.author_followers = followers
                        fetched += 1
                    await asyncio.sleep(0.3)
                except Exception as e:
                    pass

        await asyncio.gather(*[fetch(i) for i in items])
        if fetched + skipped > 0:
            print(f"[B站] 粉丝数: 获取 {fetched} 个, 跳过 {skipped} 个 (无mid)")

    # ---------- 解析 ----------

    @staticmethod
    def _clean_html(text: str) -> str:
        """去除搜索结果标题中的 <em> 高亮标签"""
        return re.sub(r"<[^>]+>", "", text or "")

    def _parse_search_item(self, raw: dict) -> ScrapedItem:
        title = self._clean_html(raw.get("title", ""))
        views = raw.get("play", 0) or 0
        if isinstance(views, str):
            views = int(views) if views.isdigit() else 0
        description = raw.get("description", "") or ""
        if not description.strip():
            description = title

        return ScrapedItem(
            platform=Platform.BILIBILI,
            title=title,
            author=raw.get("author", ""),
            author_id=str(raw.get("mid", "")),
            content=description,
            publish_time=str(raw.get("pubdate", 0)),
            url=f'https://www.bilibili.com/video/{raw.get("bvid", "")}',
            interactions={
                "views": views,
                "likes": raw.get("like", 0) or 0,
                "comments": raw.get("video_review", 0) or 0,
                "shares": raw.get("favorites", 0) or 0,
                "danmaku": raw.get("danmaku", 0) or 0,
                "coop_mark": False,
            },
            publisher_type=PublisherType.PLAYER,
            author_followers=0,
            work_views=views,
        )

    def _parse_topic_item(self, raw: dict) -> ScrapedItem:
        title = self._clean_html(raw.get("title", ""))
        owner = raw.get("owner", {}) or {}
        stat = raw.get("stat", {}) or {}
        views = stat.get("view", 0) or 0
        description = raw.get("desc", "") or ""
        if not description.strip():
            description = title

        return ScrapedItem(
            platform=Platform.BILIBILI,
            title=title,
            author=owner.get("name", ""),
            author_id=str(owner.get("mid", "")),
            content=description,
            publish_time=str(raw.get("pubdate", 0)),
            url=f'https://www.bilibili.com/video/{raw.get("bvid", "")}',
            interactions={
                "views": views,
                "likes": stat.get("like", 0) or 0,
                "comments": stat.get("comment", 0) or 0,
                "shares": stat.get("share", 0) or 0,
                "danmaku": stat.get("danmaku", 0) or 0,
                "coop_mark": False,
            },
            publisher_type=PublisherType.PLAYER,
            author_followers=0,
            work_views=views,
        )
