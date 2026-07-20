"""抖音爬虫真实链路测试"""
import sys, os, asyncio, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from scrapers.douyin import DouyinScraper


async def main():
    kw = sys.argv[1] if len(sys.argv) > 1 else "逆水寒"
    print(f"=== 测试 抖音 搜索: {kw} ===\n")

    scraper = DouyinScraper()
    scraper.game_name = kw

    items = await scraper.search_by_keyword(kw, max_items=10)
    print(f"[结果] 搜索到 {len(items)} 条视频\n")

    for i, it in enumerate(items[:10], 1):
        print(f"  #{i} {it.title[:50]}")
        print(f"      作者: {it.author} (粉丝 {it.author_followers}) | 播放 {it.work_views} | 赞 {it.interactions.get('likes',0)}")
        print(f"      {it.url}")
        print()

    if items:
        print("✅ 抖音链路验证成功")
    else:
        print("⚠️ 抖音 API 直接调用失败，可能需要 a_bogus 签名或浏览器方案")

    await scraper.close()


if __name__ == "__main__":
    asyncio.run(main())
