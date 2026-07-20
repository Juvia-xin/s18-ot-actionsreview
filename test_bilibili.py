"""B站爬虫真实链路测试 - 直接跑网络请求验证"""
import sys, os, asyncio, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from scrapers.bilibili import BilibiliScraper


async def main():
    kw = sys.argv[1] if len(sys.argv) > 1 else "逆水寒"
    print(f"=== 测试 B站 搜索: {kw} ===\n")

    scraper = BilibiliScraper()
    scraper.game_name = kw

    # 1. WBI 密钥
    keys = await scraper._get_wbi_keys()
    print(f"[1] WBI keys: img={keys[0][:12]}... sub={keys[1][:12]}...")

    # 2. 搜索 (只取少量验证)
    items = await scraper.search_by_keyword(kw, max_items=10)
    print(f"[2] 搜索到 {len(items)} 条视频\n")

    # 3. 展示结果
    for i, it in enumerate(items[:10], 1):
        print(f"  #{i} {it.title[:40]}")
        print(f"      作者: {it.author} (粉丝 {it.author_followers}) | 播放 {it.work_views} | 赞 {it.interactions['likes']}")
        print(f"      {it.url}")
        print()

    await scraper.close()

    if items:
        print("✅ B站链路验证成功：搜索+解析+粉丝数补充 全部跑通")
    else:
        print("⚠️ 未返回数据，需检查签名或cookie")


if __name__ == "__main__":
    asyncio.run(main())
