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
        """按话题/tag搜索。支持链接、tag、关键词。
        话题API + 关键词搜索 互补合并，去重后返回。"""
        from config import parse_phase_tag
        keyword, topic_id, topic_name = parse_phase_tag(tag)
        items: List[ScrapedItem] = []
        seen_keys: set = set()

        def item_key(item: ScrapedItem) -> str:
            """同一 BV 链接可能带或不带尾部斜杠，统一按 BV 号去重。"""
            match = re.search(r"/(BV[0-9A-Za-z]+)", item.url or "", re.I)
            if match:
                return f"bvid:{match.group(1).lower()}"
            return (item.url or "").rstrip("/").lower()

        def add(items_list, source_label):
            added = 0
            for item in items_list:
                key = item_key(item)
                if key and key not in seen_keys:
                    seen_keys.add(key)
                    items.append(item)
                    added += 1
            if source_label and items_list:
                print(f"[B站] {source_label} → {len(items_list)} 条 (去重后新增 {added})")

        if topic_id:
            topic_items = await self._search_topic_by_id(topic_id, max_items)
            add(topic_items, f"话题API(topic_id={topic_id})")

        search_kw = topic_name or keyword
        if search_kw:
            search_items = await self._search(search_kw, max_items)
            add(search_items, f"关键词搜索'{search_kw}'")

        if not items and keyword and keyword != search_kw:
            search_items = await self._search(keyword, max_items)
            add(search_items, f"关键词搜索(兜底)'{keyword}'")

        items = items[:max_items]
        return items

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

    async def _search_topic_by_id(self, topic_id: str, max_items: int) -> List[ScrapedItem]:
        """通过B站话题动态流获取话题下视频。"""
        client = await self._get_client()
        items: List[ScrapedItem] = []
        offset = ""
        per_page = 20

        while len(items) < max_items:
            params = {
                "topic_id": topic_id,
                "sort_by": 0,
                "page_size": per_page,
                "features": "itemOpusStyle,listOnlyfans,opusBigCover,onlyfansVote,decorationCard",
            }
            if offset:
                params["offset"] = offset
            try:
                resp = await client.get(
                    "https://api.bilibili.com/x/polymer/web-dynamic/v1/feed/topic",
                    params=params,
                )
                data = resp.json()
            except Exception as e:
                print(f"[B站] 话题动态流请求失败 offset={offset or '<first>'}: {e}")
                break

            if data.get("code") != 0:
                print(f"[B站] 话题动态流错误 code={data.get('code')} msg={data.get('message')}")
                break

            topic_card_list = data.get("data", {}).get("topic_card_list", {}) or {}
            cards = topic_card_list.get("items", []) or []
            if not cards:
                break

            for raw in cards:
                item = self._parse_topic_item(raw)
                if item:
                    items.append(item)

            if not topic_card_list.get("has_more"):
                break
            next_offset = topic_card_list.get("offset", "")
            if not next_offset or next_offset == offset:
                break
            offset = next_offset
            await asyncio.sleep(0.3)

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
                    print(f"[B站] 粉丝数获取失败 mid={mid}: {e}")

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

    @staticmethod
    def _parse_count(value) -> int:
        if isinstance(value, (int, float)):
            return int(value)
        text = str(value or "").strip().lower()
        try:
            if text.endswith("万"):
                return int(float(text[:-1]) * 10000)
            if text.endswith("亿"):
                return int(float(text[:-1]) * 100000000)
            return int(float(text.replace(",", "")))
        except (ValueError, TypeError):
            return 0

    def _parse_topic_item(self, raw: dict) -> Optional[ScrapedItem]:
        if "dynamic_card_item" in raw:
            return self._parse_topic_dynamic_item(raw)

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
                "topic_matched": True,
            },
            publisher_type=PublisherType.PLAYER,
            author_followers=0,
            work_views=views,
        )

    def _parse_topic_dynamic_item(self, raw: dict) -> Optional[ScrapedItem]:
        card = raw.get("dynamic_card_item", {}) or {}
        modules = card.get("modules", {}) or {}
        author = modules.get("module_author", {}) or {}
        dynamic = modules.get("module_dynamic", {}) or {}
        major = dynamic.get("major", {}) or {}
        archive = major.get("archive", {}) or {}
        if not archive:
            return None

        desc = archive.get("desc", "") or ""
        dynamic_desc = dynamic.get("desc", {}) or {}
        if not desc and isinstance(dynamic_desc, dict):
            desc = dynamic_desc.get("text", "") or ""
        title = self._clean_html(archive.get("title", ""))
        if not desc.strip():
            desc = title

        stat = archive.get("stat", {}) or {}
        module_stat = modules.get("module_stat", {}) or {}
        views = self._parse_count(stat.get("play", 0))
        bvid = archive.get("bvid", "")
        url = archive.get("jump_url", "") or f"//www.bilibili.com/video/{bvid}/"
        if url.startswith("//"):
            url = "https:" + url

        return ScrapedItem(
            platform=Platform.BILIBILI,
            title=title,
            author=author.get("name", ""),
            author_id=str(author.get("mid", "")),
            content=desc,
            publish_time=str(author.get("pub_ts", 0)),
            url=url,
            interactions={
                "views": views,
                "likes": self._parse_count((module_stat.get("like", {}) or {}).get("count", 0)),
                "comments": self._parse_count((module_stat.get("comment", {}) or {}).get("count", 0)),
                "shares": self._parse_count((module_stat.get("forward", {}) or {}).get("count", 0)),
                "danmaku": self._parse_count(stat.get("danmaku", 0)),
                "coop_mark": False,
                "topic_matched": True,
            },
            publisher_type=PublisherType.PLAYER,
            author_followers=0,
            work_views=views,
        )
