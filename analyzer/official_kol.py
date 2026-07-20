"""官方内容分析 + KOL内容分析"""

import re
import html
from typing import List, Dict
from collections import Counter
from config import ScrapedItem, PublisherType, ANALYSIS_CONFIG


def _fmt_ts(ts_str: str) -> str:
    """格式化 Unix 时间戳为可读日期"""
    try:
        from datetime import datetime
        ts = float(ts_str)
        if ts < 100000000000:
            pass
        else:
            ts = ts / 1000
        return datetime.fromtimestamp(ts).strftime("%m-%d %H:%M")
    except (ValueError, TypeError, OSError):
        return ts_str[:16] if ts_str else "?"


def _make_summary(title: str, content: str, max_len: int = 80) -> str:
    """基于标题+内容生成视频内容简要总结"""
    title = html.unescape(title.strip())
    content = html.unescape(content.strip())
    text = title
    if content and content != title:
        text = title + " — " + content
    text = re.sub(r'https?://\S+|www\.\S+', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) <= max_len:
        return text
    return text[:max_len-1].rsplit(" ", 1)[0] + "…"


_URL_FRAGMENTS = {"https", "http", "www", "com", "cn", "net", "org", "html", "htm"}
_TRASH_STOPWORDS = {
    "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一",
    "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着",
    "没有", "看", "好", "自己", "这", "他", "她", "它", "们", "那", "些",
    "什么", "怎么", "如何", "为", "被", "把", "从", "与", "及", "或",
    "但", "而", "只", "可", "能", "让", "对", "向", "比", "还", "又",
    "更", "最", "太", "真", "都", "就", "才", "却", "只", "便", "则",
    "过", "来", "去", "出", "进", "上", "下", "里", "外", "中", "前",
    "吗", "呢", "吧", "啊", "哦", "嗯", "哈", "呀", "哇", "哎", "喂",
    "amp", "quot", "gt", "lt", "nbsp",  # HTML 实体碎片
    "BV",  # B站视频号
}
_JIEBA_AVAILABLE = False
try:
    import jieba
    _JIEBA_AVAILABLE = True
except ImportError:
    pass


def analyze_official(items: List[ScrapedItem]) -> dict:
    """官方内容分析：
    - 发布时间线
    - 内容类型分布
    - 核心信息点提取（高频关键词）
    """
    if not items:
        return {"count": 0, "message": "未发现官方内容"}

    sorted_items = sorted(items, key=lambda x: x.publish_time)
    keywords = _extract_top_keywords([i.title + i.content for i in items])

    return {
        "count": len(items),
        "time_span": {
            "start": _fmt_ts(sorted_items[0].publish_time),
            "end": _fmt_ts(sorted_items[-1].publish_time),
        },
        "timeline": [
            {
                "time": _fmt_ts(i.publish_time),
                "title": i.title,
                "url": i.url,
                "platform": i.platform.value,
                "interactions": i.interactions,
            }
            for i in sorted_items
        ],
        "top_keywords": keywords,
        "content_type_breakdown": _content_type_distribution(items),
        "total_interactions": _sum_interactions(items),
    }


def analyze_kol(
    items: List[ScrapedItem],
    official_items: List[ScrapedItem] = None,
    kol_confirmed: List[ScrapedItem] = None,
    kol_suspected: List[ScrapedItem] = None,
) -> dict:
    """KOL内容分析：
    - 选题方向聚类
    - 话术重合度（与官方信息点对比）
    - KOL影响力分布（含粉丝量+播放量）
    - 区分确认KOL vs 疑似水下KOL
    """
    if not items:
        return {"count": 0, "confirmed_count": 0, "suspected_count": 0, "message": "未发现KOL内容"}

    confirmed = kol_confirmed or []
    suspected = kol_suspected or []

    kol_keywords = _extract_top_keywords([i.title + i.content for i in items])

    official_keywords = set()
    if official_items:
        official_kw = _extract_top_keywords([i.title + i.content for i in official_items])
        official_keywords = {kw["word"] for kw in official_kw}

    overlap_keywords = []
    for kw in kol_keywords:
        if kw["word"] in official_keywords:
            overlap_keywords.append(kw)

    overlap_ratio = len(overlap_keywords) / len(kol_keywords) if kol_keywords else 0

    sorted_by_influence = sorted(items, key=lambda x: sum(x.interactions.values()), reverse=True)

    def _fmt_kol_item(item: ScrapedItem) -> dict:
        summary = _make_summary(item.title, item.content)
        return {
            "author": item.author,
            "title": item.title,
            "content_summary": summary,
            "url": item.url,
            "platform": item.platform.value,
            "interactions": item.interactions,
            "kol_signals": item.kol_signals,
            "kol_confidence": item.kol_confidence,
            "author_followers": item.author_followers,
            "work_views": item.work_views,
        }

    return {
        "count": len(items),
        "confirmed_count": len(confirmed),
        "suspected_count": len(suspected),
        "top_keywords": kol_keywords,
        "message_overlap_with_official": {
            "overlapping_keywords": overlap_keywords,
            "overlap_ratio": round(overlap_ratio, 3),
            "is_highly_aligned": overlap_ratio >= ANALYSIS_CONFIG["kol_message_similarity_threshold"],
        },
        "top_kols": [_fmt_kol_item(i) for i in sorted_by_influence[:10]],
        "confirmed_kols": [_fmt_kol_item(i) for i in sorted(confirmed, key=lambda x: sum(x.interactions.values()), reverse=True)[:10]],
        "suspected_kols": [_fmt_kol_item(i) for i in sorted(suspected, key=lambda x: sum(x.interactions.values()), reverse=True)[:10]],
        "total_interactions": _sum_interactions(items),
        "total_followers": sum(item.author_followers for item in items),
        "avg_work_views": round(sum(item.work_views for item in items) / len(items)) if items else 0,
    }


def _extract_top_keywords(texts: List[str], top_n: int = None) -> List[Dict]:
    """提取高频关键词（优先jieba分词，回退简易分词）"""
    if top_n is None:
        top_n = ANALYSIS_CONFIG["top_n_keywords"]

    all_words = []
    for text in texts:
        words = _tokenize(text)
        all_words.extend(words)

    counter = Counter(all_words)
    return [
        {"word": w, "count": c}
        for w, c in counter.most_common(top_n)
    ]


def _simple_tokenize(text: str) -> List[str]:
    """简易分词，排除单字、停用词、URL碎片、过长token"""
    text = html.unescape(text)
    text = re.sub(r'https?://\S+|www\.\S+', ' ', text)
    text = re.sub(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', ' ', text)

    stops = _TRASH_STOPWORDS
    url_frags = _URL_FRAGMENTS
    words = []
    current = ""
    for ch in text:
        if ch.isalpha() or (ch in "🚀💪🔥⭐💯✨⬆️⬇️"):
            current += ch
        else:
            word = current.strip().lower()
            cl = len(current)
            if cl >= 2 and cl <= 20 and word not in stops and word not in url_frags:
                words.append(word)
            current = ""
    word = current.strip().lower()
    cl = len(current)
    if cl >= 2 and cl <= 20 and word not in stops and word not in url_frags:
        words.append(word)
    return words


def _tokenize(text: str) -> List[str]:
    """优先使用 jieba 分词，回退到简易分词"""
    text = html.unescape(text)
    text = re.sub(r'https?://\S+|www\.\S+', ' ', text)

    if _JIEBA_AVAILABLE:
        words = jieba.lcut(text)
    else:
        return _simple_tokenize(text)

    stops = _TRASH_STOPWORDS
    url_frags = _URL_FRAGMENTS
    result = []
    for w in words:
        w = w.strip()
        if not w:
            continue
        wl = w.lower()
        if (len(w) >= 2 and len(w) <= 20
                and wl not in stops
                and wl not in url_frags
                and not re.match(r'^[a-z]{1,3}$', wl)
                and not re.match(r'^bv[\w]+$', wl)
                and not w.isdigit()):
            result.append(w)
    return result


def _content_type_distribution(items: List[ScrapedItem]) -> Dict[str, int]:
    counter = Counter(i.platform.value for i in items)
    return dict(counter)


def _sum_interactions(items: List[ScrapedItem]) -> dict:
    total = {"views": 0, "likes": 0, "comments": 0, "shares": 0}
    for item in items:
        for k in total:
            total[k] += item.interactions.get(k, 0)
    return total
