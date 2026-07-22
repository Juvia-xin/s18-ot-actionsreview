"""FastAPI 主入口"""

from datetime import datetime
from typing import Optional, List
from fastapi import FastAPI, Query, Request, Body
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import json
import os
import uuid
import re
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from config import ScrapedItem, PublisherType, Platform, parse_phase_tag
from scrapers.bilibili import BilibiliScraper
from scrapers.douyin import DouyinScraper
from scrapers.base import KOLClassifier
from analyzer.official_kol import analyze_official, analyze_kol
from analyzer.player_strategy import analyze_player, analyze_strategy
from reporter.builder import build_full_page, build_report_body
from report_storage import ReportStorage, REPORT_SCHEMA_VERSION

APP_VERSION = "1.1.0"
ANALYSIS_FRAMEWORK_VERSION = "ODCIE-2.1-business"
PROJECT_ROOT = Path(__file__).resolve().parent

app = FastAPI(title="游戏阶段分析工具", version=APP_VERSION)

data_dir = os.path.join(os.path.dirname(__file__), "data", "reports")
os.makedirs(data_dir, exist_ok=True)
storage = ReportStorage(data_dir)

logger = logging.getLogger("ot_actionsreview")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    handler = RotatingFileHandler(PROJECT_ROOT / "server.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)

INDEX_HTML_PATH = os.path.join(os.path.dirname(__file__), "reporter", "index_template.html")


@app.on_event("startup")
async def startup_tasks():
    removed = storage.cleanup_expired_temps()
    logger.info("service_started version=%s framework=%s pid=%s cwd=%s expired_temps=%s", APP_VERSION, ANALYSIS_FRAMEWORK_VERSION, os.getpid(), os.getcwd(), removed)


@app.get("/api/health", response_class=JSONResponse)
async def health():
    return {
        "status": "ok", "app_version": APP_VERSION,
        "analysis_framework_version": ANALYSIS_FRAMEWORK_VERSION,
        "report_schema_version": REPORT_SCHEMA_VERSION,
        "pid": os.getpid(), "working_directory": os.getcwd(),
        "project_root": str(PROJECT_ROOT), "server_time": datetime.now().isoformat(timespec="seconds"),
    }


def _content_key(item: ScrapedItem) -> str:
    """跨接口统一内容主键，避免同一 BV 因 URL 格式差异重复。"""
    match = re.search(r"/(BV[0-9A-Za-z]+)", item.url or "", re.I)
    if match:
        return f"{item.platform.value}:bvid:{match.group(1).lower()}"
    normalized_url = (item.url or "").split("?", 1)[0].rstrip("/").lower()
    return f"{item.platform.value}:{normalized_url or (item.author + '|' + item.title).lower()}"


def _dedupe_items(items: List[ScrapedItem]) -> List[ScrapedItem]:
    unique = {}
    for item in items:
        key = _content_key(item)
        if key not in unique:
            unique[key] = item
        else:
            # 优先保留字段更完整的版本，同时合并话题命中等互动标记。
            current = unique[key]
            if len(item.content or "") > len(current.content or ""):
                current.content = item.content
            current.interactions.update({k: v for k, v in item.interactions.items() if v})
            current.author_followers = max(current.author_followers, item.author_followers)
            current.work_views = max(current.work_views, item.work_views)
    return list(unique.values())


@app.get("/", response_class=HTMLResponse)
async def index():
    if os.path.exists(INDEX_HTML_PATH):
        with open(INDEX_HTML_PATH, "r", encoding="utf-8") as f:
            return f.read()
    return _fallback_index()


@app.get("/api/analyze", response_class=JSONResponse)
async def analyze(
    game_name: str = Query(..., description="游戏名称"),
    phase_tag: str = Query(..., description="阶段tag，如 #xx游戏首曝"),
    platforms: str = Query("bilibili,douyin", description="目标平台，逗号分隔"),
    include_player: bool = Query(True, description="是否抓取玩家视角补充"),
    player_keywords: str = Query("", description="玩家视角搜索关键词，逗号分隔"),
    mock: bool = Query(False, description="使用模拟数据（无爬虫时调试用）"),
):
    """执行分析并生成报告"""
    if mock:
        return await _mock_analyze(game_name, phase_tag, platforms)

    platform_list = [p.strip() for p in platforms.split(",") if p.strip()]

    scrapers = []
    if "bilibili" in platform_list:
        s = BilibiliScraper()
        s.game_name = game_name
        scrapers.append(s)
    if "douyin" in platform_list:
        s = DouyinScraper()
        s.game_name = game_name
        scrapers.append(s)

    # Phase 1: 抓取 tag 内容
    raw_tag_items: List[ScrapedItem] = []
    for scraper in scrapers:
        try:
            items = await scraper.search_by_tag(phase_tag)
            raw_tag_items.extend(items)
        except Exception as e:
            print(f"[Main] {scraper.platform_name} tag搜索失败: {e}")

    raw_tag_items = _dedupe_items(raw_tag_items)

    # 第一轮标注：仅识别官方号（严格匹配：mid精确/游戏名直等/官方+游戏名）
    official_items = []
    for item in raw_tag_items:
        if KOLClassifier.is_official_account(item.author, game_name, item.author_id):
            item.publisher_type = PublisherType.OFFICIAL
            official_items.append(item)
    print(f"[Main] 第一轮标注: 官方号 {len(official_items)} 个 / 共 {len(raw_tag_items)} 条")

    # 第二轮标注：用官方内容作为上下文，进行 L1 + L2 KOL识别
    non_official = [i for i in raw_tag_items if i.publisher_type != PublisherType.OFFICIAL]
    annotated = []
    for scraper in scrapers:
        scraper_items = [i for i in non_official if i.platform == scraper.platform_name]
        if scraper_items:
            annotated.extend(scraper.annotate(scraper_items, official_items))

    # 第二轮同时也把官方号加回来
    all_tag_items = official_items + annotated

    # 按发布者分类
    kol_confirmed = [i for i in all_tag_items if i.publisher_type == PublisherType.KOL_CONFIRMED]
    kol_suspected = [i for i in all_tag_items if i.publisher_type == PublisherType.KOL_SUSPECTED]

    # KOL 相关性过滤: 话题页命中的内容天然相关；关键词搜索结果仍需标题/内容包含游戏名
    gn = game_name.lower()
    kol_confirmed = [
        i for i in kol_confirmed
        if i.interactions.get("topic_matched") or gn in (i.title + i.content).lower()
    ]
    kol_suspected = [
        i for i in kol_suspected
        if i.interactions.get("topic_matched") or gn in (i.title + i.content).lower()
    ]
    kol_all = _dedupe_items(kol_confirmed + kol_suspected)
    tag_player_items = _dedupe_items([i for i in all_tag_items if i.publisher_type == PublisherType.PLAYER])

    # Phase 2: 关键词搜索玩家视角
    all_player_items: List[ScrapedItem] = []
    if include_player:
        parsed_kw, _, _ = parse_phase_tag(phase_tag)
        kw_list = [parsed_kw]
        if player_keywords:
            kw_list.extend([k.strip() for k in player_keywords.split(",") if k.strip()])

        for scraper in scrapers:
            for kw in set(kw_list):
                try:
                    items = await scraper.search_by_keyword(kw)
                    for item in items:
                        item.publisher_type = PublisherType.PLAYER
                    all_player_items.extend(items)
                except Exception as e:
                    print(f"[Main] {scraper.platform_name} 关键词 '{kw}' 搜索失败: {e}")

    all_player = _dedupe_items(tag_player_items + all_player_items)

    # 关闭爬虫的网络连接
    for scraper in scrapers:
        close = getattr(scraper, "close", None)
        if close:
            try:
                await close()
            except Exception:
                pass

    # Phase 3: 分析
    official_items = _dedupe_items(official_items)
    official_result = analyze_official(official_items, game_name=game_name)
    kol_result = analyze_kol(kol_all, official_items, kol_confirmed, kol_suspected)
    player_result = analyze_player(
        all_player,
        official_keywords=[kw["word"] for kw in official_result.get("top_keywords", [])]
    )
    strategy_result = analyze_strategy(official_result, kol_result, player_result)

    # Phase 4: 生成报告（先不持久化，等用户确认保存）
    gen_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    safe_tag, _, _ = parse_phase_tag(phase_tag)
    safe_tag = safe_tag.replace("#", "").replace("/", "_").replace("?", "_").replace("&", "_").replace("=", "_").replace(":", "_")[:30]
    report_id = f"{game_name}_{safe_tag}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    temp_id = f"temp_{uuid.uuid4().hex[:8]}"

    # 仅存 JSON 数据到临时位置
    report_data = {
        "game_name": game_name,
        "phase_tag": phase_tag,
        "gen_time": gen_time,
        "official": official_result,
        "kol": kol_result,
        "player": player_result,
        "strategy": strategy_result,
    }
    temp_data_path = os.path.join(data_dir, f"{temp_id}.json")
    storage.cleanup_expired_temps()
    storage.write_json(f"{temp_id}.json", report_data)

    report_html = build_report_body(
        game_name, phase_tag, official_result, kol_result, player_result, strategy_result, gen_time
    )

    return {
        "report_id": report_id,
        "temp_id": temp_id,
        "gen_time": gen_time,
        "game_name": game_name,
        "phase_tag": phase_tag,
        "summary": {
            "total_items": len(all_tag_items) + len(all_player_items),
            "official_count": len(official_items),
            "kol_confirmed_count": len(kol_confirmed),
            "kol_suspected_count": len(kol_suspected),
            "kol_total_count": len(kol_all),
            "player_count": len(all_player),
        },
        "data": report_data,
        "report_html": report_html,
        "app_version": APP_VERSION,
        "analysis_framework_version": ANALYSIS_FRAMEWORK_VERSION,
        "schema_version": REPORT_SCHEMA_VERSION,
    }


@app.post("/api/save", response_class=JSONResponse)
async def save_report(data: dict = Body(...)):
    """保存报告到正式存储，所有有权限用户可见"""
    temp_id = data.get("temp_id", "")
    game_name = data.get("game_name", "未知")
    phase_tag = data.get("phase_tag", "未知")
    gen_time = data.get("gen_time", "")
    report_data = data.get("data", {})

    # 解析 phase_tag 获取干净关键词用于文件名
    safe_kw, _, _ = parse_phase_tag(phase_tag)
    safe_tag = safe_kw.replace("#", "").replace("/", "_").replace("?", "_").replace("&", "_").replace("=", "_").replace(":", "_")[:30]
    report_id = f"{game_name}_{safe_tag}_{datetime.now().strftime('%Y%m%d%H%M%S')}"

    # 保存 JSON
    json_path = os.path.join(data_dir, f"{report_id}.json")
    storage.write_json(f"{report_id}.json", {
            "game_name": game_name,
            "phase_tag": phase_tag,
            "gen_time": gen_time,
            "schema_version": REPORT_SCHEMA_VERSION,
            "app_version": APP_VERSION,
            "report_data": report_data,
        })

    # 生成完整 HTML 报告
    html_content = build_full_page(
        game_name=game_name,
        phase_tag=phase_tag,
        official_data=report_data.get("official", {}),
        kol_data=report_data.get("kol", {}),
        player_data=report_data.get("player", {}),
        strategy_data=report_data.get("strategy", {}),
        gen_time=gen_time,
    )
    html_path = os.path.join(data_dir, f"{report_id}.html")
    storage.write_text(f"{report_id}.html", html_content)

    # 清理临时文件
    storage.delete_temp(temp_id)

    return {"report_id": report_id, "report_url": f"/report/{report_id}"}


@app.get("/report/{report_id}", response_class=HTMLResponse)
async def view_report(report_id: str):
    report_path = os.path.join(data_dir, f"{report_id}.html")
    if os.path.exists(report_path):
        with open(report_path, "r", encoding="utf-8") as f:
            return f.read()
    return HTMLResponse("<h2>报告未找到</h2>", status_code=404)


@app.get("/api/reports", response_class=JSONResponse)
async def list_reports():
    storage.cleanup_expired_temps()
    return storage.list_reports()


async def _mock_analyze(game_name: str, phase_tag: str, platforms: str):
    """使用模拟数据测试完整管线"""
    from datetime import timedelta
    from config import KOLConfidence, Platform

    base = datetime(2026, 7, 10, 12, 0, 0)

    def mk(**kw):
        d = dict(platform=Platform.BILIBILI, title="", author="", author_id="0", content="",
                 publish_time=str(int(base.timestamp())), url="#",
                 interactions={"views": 0, "likes": 0, "comments": 0, "shares": 0},
                 publisher_type=PublisherType.PLAYER, author_followers=0, work_views=0)
        d.update(kw)
        return ScrapedItem(**d)

    official_items = [
        mk(title=f"{game_name} · 首曝PV | 实机演示", author=f"{game_name}官方", platform=Platform.BILIBILI,
           content=f"{game_name} 首曝 实机演示 开放世界 武侠 画质 技术突破",
           interactions={"views": 2500000, "likes": 180000, "comments": 45000, "shares": 62000},
           publisher_type=PublisherType.OFFICIAL, work_views=2500000),
        mk(title=f"{game_name}首曝！预约开启", author=f"{game_name}官方", platform=Platform.DOUYIN,
           content=f"{game_name} 首曝 预约 双端互通 跨平台",
           interactions={"views": 1800000, "likes": 120000, "comments": 32000, "shares": 48000},
           publisher_type=PublisherType.OFFICIAL, work_views=1800000),
        mk(title=f"开发者日志：{game_name}的开发理念", author=f"{game_name}官方", platform=Platform.BILIBILI,
           content=f"开发理念 技术创新 美术风格 沉浸感",
           interactions={"views": 890000, "likes": 72000, "comments": 18000, "shares": 21000},
           publisher_type=PublisherType.OFFICIAL, work_views=890000,
           publish_time=str(int((base + timedelta(hours=48)).timestamp()))),
    ]

    konf = KOLConfidence.CONFIRMED
    kol_confirmed = [
        mk(title=f"【{game_name}】首曝实机！画质惊艳｜感谢邀请", author="游戏老司机", platform=Platform.BILIBILI,
           content=f"{game_name} 实机 画质 感谢邀请 首曝 开放世界 战斗",
           interactions={"views": 680000, "likes": 45000, "comments": 12000, "coop_mark": True},
           publisher_type=PublisherType.KOL_CONFIRMED, kol_signals=["平台商业合作标识"],
           kol_confidence=konf, author_followers=3200000, work_views=680000,
           publish_time=str(int((base + timedelta(hours=3)).timestamp()))),
        mk(title=f"品牌合作｜{game_name}首曝PV细节解析", author="资深游戏测评", platform=Platform.BILIBILI,
           content=f"{game_name} 品牌合作 首曝 画面 角色 场景 技术",
           interactions={"views": 520000, "likes": 38000, "comments": 9500},
           publisher_type=PublisherType.KOL_CONFIRMED, kol_signals=["内容含商单声明关键词"],
           kol_confidence=konf, author_followers=1500000, work_views=520000,
           publish_time=str(int((base + timedelta(hours=5)).timestamp()))),
        mk(title=f"{game_name}首曝！美术生狂喜的国风美学", author="美术鉴赏家", platform=Platform.DOUYIN,
           content=f"{game_name} 国风 美术 视觉设计 首曝",
           interactions={"views": 920000, "likes": 76000, "comments": 18000, "coop_mark": True},
           publisher_type=PublisherType.KOL_CONFIRMED, kol_signals=["平台商业合作标识"],
           kol_confidence=konf, author_followers=5800000, work_views=920000,
           publish_time=str(int((base + timedelta(hours=4)).timestamp()))),
        mk(title=f"{game_name}：可能是今年最强武侠", author="硬核游戏评测", platform=Platform.BILIBILI,
           content=f"{game_name} 首曝 武侠 最强 期待值 玩法分析",
           interactions={"views": 410000, "likes": 29000, "comments": 7200, "coop_mark": True},
           publisher_type=PublisherType.KOL_CONFIRMED, kol_signals=["平台商业合作标识"],
           kol_confidence=konf, author_followers=2200000, work_views=410000,
           publish_time=str(int((base + timedelta(hours=6)).timestamp()))),
    ]

    ksp = KOLConfidence.SUSPECTED
    kol_suspected = [
        mk(title=f"首曝PV太震撼了，这才是我想要的武侠", author="独立游戏猎人", platform=Platform.BILIBILI,
           content=f"{game_name} 首曝 PV 武侠 开放世界 期待 画质 实机 战斗 场景",
           interactions={"views": 350000, "likes": 28000, "comments": 6500},
           publisher_type=PublisherType.KOL_SUSPECTED,
           kol_signals=["高粉账号(180万粉)", "爆款作品(35万播放)", "节奏同步", "话术高重合"],
           kol_confidence=ksp, author_followers=1800000, work_views=350000,
           publish_time=str(int((base + timedelta(hours=2)).timestamp()))),
        mk(title=f"我发现了{game_name}首曝PV里藏着的秘密", author="剧情解析君", platform=Platform.DOUYIN,
           content=f"{game_name} 首曝 剧情 世界观 隐藏细节 分析 彩蛋",
           interactions={"views": 580000, "likes": 42000, "comments": 11000},
           publisher_type=PublisherType.KOL_SUSPECTED,
           kol_signals=["高粉账号(350万粉)", "爆款作品(58万播放)", "节奏同步", "话术高重合"],
           kol_confidence=ksp, author_followers=3500000, work_views=580000,
           publish_time=str(int((base + timedelta(hours=1)).timestamp()))),
    ]

    players = [
        mk(title=f"{game_name}首曝了，大家觉得怎么样？", author="普通玩家一号",
           content=f"{game_name} 首曝 画质不错 但怕氪金 希望良心一点",
           interactions={"views": 120000, "likes": 8500, "comments": 3200},
           author_followers=2300, work_views=120000,
           publish_time=str(int((base + timedelta(hours=12)).timestamp()))),
        mk(title="这画质是PC还是手游？别又是PPT", author="老实人56号",
           content=f"{game_name} 首曝 是手游吗 实机还是播片 画质 怀疑",
           interactions={"views": 98000, "likes": 6200, "comments": 4800},
           author_followers=800, work_views=98000,
           publish_time=str(int((base + timedelta(hours=8)).timestamp()))),
        mk(title=f"会和天刀一样又肝又氪吗", author="老玩家回忆",
           content=f"{game_name} 天刀 氪金 肝 对比 氪 担心",
           interactions={"views": 156000, "likes": 11200, "comments": 7200},
           author_followers=5600, work_views=156000,
           publish_time=str(int((base + timedelta(hours=10)).timestamp()))),
        mk(title="开放世界+武侠，我可以！希望不是PV诈骗", author="武侠迷小王",
           content=f"{game_name} 开放世界 武侠 期待 又怕受伤害 PV 诈骗 良心",
           interactions={"views": 88000, "likes": 7800, "comments": 2900},
           author_followers=1500, work_views=88000,
           publish_time=str(int((base + timedelta(hours=15)).timestamp()))),
        mk(title=f"{game_name}首曝PV里的门派猜猜看", author="技术流玩家",
           content=f"{game_name} 首曝 门派 职业 猜测 分析 战斗",
           interactions={"views": 75000, "likes": 5400, "comments": 2100},
           author_followers=3200, work_views=75000,
           publish_time=str(int((base + timedelta(hours=20)).timestamp()))),
        mk(title=f"{game_name}首曝这波宣传也太猛了", author="吃瓜路人甲",
           content=f"{game_name} 首曝 铺天盖地 宣传 到处都是",
           interactions={"views": 62000, "likes": 3900, "comments": 1500},
           author_followers=900, work_views=62000,
           publish_time=str(int((base + timedelta(hours=18)).timestamp()))),
    ]

    kol_all = kol_confirmed + kol_suspected

    official_result = analyze_official(official_items, game_name=game_name)
    kol_result = analyze_kol(kol_all, official_items, kol_confirmed, kol_suspected)
    player_result = analyze_player(
        players,
        official_keywords=[kw["word"] for kw in official_result.get("top_keywords", [])]
    )
    strategy_result = analyze_strategy(official_result, kol_result, player_result)

    gen_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    safe_tag = phase_tag.replace("#", "").replace("/", "_").replace("?", "_").replace("&", "_").replace("=", "_").replace(":", "_")[:30]
    report_id = f"{game_name}_{safe_tag}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    temp_id = f"temp_{uuid.uuid4().hex[:8]}"

    report_data = {
        "game_name": game_name, "phase_tag": phase_tag, "gen_time": gen_time,
        "official": official_result, "kol": kol_result,
        "player": player_result, "strategy": strategy_result,
    }
    temp_data_path = os.path.join(data_dir, f"{temp_id}.json")
    storage.write_json(f"{temp_id}.json", report_data)

    report_html = build_report_body(
        game_name, phase_tag, official_result, kol_result, player_result, strategy_result, gen_time
    )

    return {
        "report_id": report_id, "temp_id": temp_id, "gen_time": gen_time,
        "game_name": game_name, "phase_tag": phase_tag,
        "summary": {
            "total_items": len(official_items) + len(kol_all) + len(players),
            "official_count": len(official_items),
            "kol_confirmed_count": len(kol_confirmed),
            "kol_suspected_count": len(kol_suspected),
            "kol_total_count": len(kol_all),
            "player_count": len(players),
        },
        "data": report_data, "report_html": report_html,
        "app_version": APP_VERSION, "analysis_framework_version": ANALYSIS_FRAMEWORK_VERSION,
        "schema_version": REPORT_SCHEMA_VERSION,
    }


def _fallback_index() -> str:
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>游戏阶段分析工具</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,sans-serif;background:#0f1117;color:#e1e4e8}
.container{max-width:640px;margin:80px auto;padding:24px}
h1{text-align:center;color:#f0f6fc;margin-bottom:32px}
.form-group{margin-bottom:20px}
label{display:block;color:#8b949e;font-size:13px;margin-bottom:6px}
input,textarea{width:100%;padding:10px 12px;background:#161b22;border:1px solid #21262d;border-radius:6px;color:#f0f6fc;font-size:14px}
input:focus,textarea:focus{outline:none;border-color:#1f6feb}
button{width:100%;padding:12px;background:#238636;color:#fff;border:none;border-radius:6px;font-size:15px;cursor:pointer}
button:hover{background:#2ea043}
</style>
</head>
<body>
<div class="container">
<h1>游戏阶段分析工具</h1>
<form id="analyzeForm">
<div class="form-group"><label>游戏名称</label><input type="text" id="gameName" placeholder="如：逆水寒" required></div>
<div class="form-group"><label>阶段 Tag / 话题</label><input type="text" id="phaseTag" placeholder="如：#逆水寒首曝" required></div>
<div class="form-group"><label>目标平台</label><input type="text" id="platforms" placeholder="bilibili,douyin（逗号分隔）" value="bilibili,douyin"></div>
<div class="form-group"><label>玩家视角关键词（可选）</label><input type="text" id="playerKeywords" placeholder="逗号分隔，如：逆水寒,首曝实机"></div>
<button type="submit">开始分析</button>
</form>
</div>
<script>
document.getElementById('analyzeForm').addEventListener('submit',async(e)=>{
e.preventDefault();
const params=new URLSearchParams({
game_name:document.getElementById('gameName').value,
phase_tag:document.getElementById('phaseTag').value,
platforms:document.getElementById('platforms').value,
player_keywords:document.getElementById('playerKeywords').value
});
window.location.href='/api/analyze?'+params.toString();
});
</script>
</body>
</html>"""


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
