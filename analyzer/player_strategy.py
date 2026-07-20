"""玩家舆论分析 + ODCIE策略反推框架"""

from typing import List, Dict
from collections import Counter
from config import ScrapedItem
from analyzer.official_kol import _extract_top_keywords, _tokenize, _sum_interactions


def analyze_player(items: List[ScrapedItem], official_keywords: List[str] = None) -> dict:
    if not items:
        return {"count": 0, "message": "未发现玩家内容"}

    player_keywords = _extract_top_keywords([i.title + i.content for i in items])

    attention_gap = []
    if official_keywords:
        official_kw_set = set(official_keywords)
        for kw in player_keywords:
            covered = kw["word"] in official_kw_set
            attention_gap.append({
                "word": kw["word"], "count": kw["count"], "covered_by_official": covered,
            })
        uncovered = [g for g in attention_gap if not g["covered_by_official"]]
        covered = [g for g in attention_gap if g["covered_by_official"]]
    else:
        uncovered = player_keywords
        covered = []
        attention_gap = [{"word": kw["word"], "count": kw["count"], "covered_by_official": False} for kw in player_keywords]

    sentiment = _analyze_sentiment([i.title + i.content for i in items])

    return {
        "count": len(items),
        "top_keywords": player_keywords,
        "attention_gap": {
            "player_only_topics": uncovered[:15],
            "aligned_topics": covered[:15],
            "gap_ratio": round(len(uncovered) / len(attention_gap), 3) if attention_gap else 0,
        },
        "sentiment": sentiment,
        "total_interactions": _sum_interactions(items),
    }


def analyze_strategy(official_data: dict, kol_data: dict, player_data: dict) -> dict:
    """ODCIE 策略反推框架：
    Observation → 现象收集
    Diagnosis  → 策略诊断
    Conclusion → 策略结论
    Implication → 行动启示
    Evaluation → 效果验证
    """
    core_messages = [kw["word"] for kw in official_data.get("top_keywords", [])[:6]]
    official_words = set(core_messages)
    kol_alignment = kol_data.get("message_overlap_with_official", {})
    gap = player_data.get("attention_gap", {})

    # ========== O: 现象收集 ==========
    official_platforms = {}
    if official_data.get("timeline"):
        for t in official_data["timeline"]:
            p = t.get("platform", "")
            official_platforms[p] = official_platforms.get(p, 0) + 1

    observation = {
        "官方动作": {
            "内容数量": official_data.get("count", 0),
            "核心信息点": core_messages,
            "发布平台": official_platforms,
            "总曝光": _fmt_num(official_data.get("total_interactions", {}).get("views", 0)),
        },
        "KOL生态": {
            "确认KOL": kol_data.get("confirmed_count", 0),
            "疑似水下KOL": kol_data.get("suspected_count", 0),
            "总覆盖粉丝": _fmt_num(kol_data.get("total_followers", 0)),
            "信息对齐度": f"{kol_alignment.get('overlap_ratio', 0):.0%}",
        },
        "玩家反馈": {
            "玩家内容数": player_data.get("count", 0),
            "正面占比": f"{player_data.get('sentiment', {}).get('positive_ratio', 0):.0%}",
            "负面占比": f"{player_data.get('sentiment', {}).get('negative_ratio', 0):.0%}",
            "未覆盖热议词": [g["word"] for g in gap.get("player_only_topics", [])[:5]],
        },
    }

    # ========== D: 策略诊断 ==========
    diagnosis = []
    # 诊断1: 平台策略
    if official_platforms:
        main_platform = max(official_platforms, key=official_platforms.get)
        diagnosis.append(f"主阵地: {main_platform}，{list(official_platforms.keys())}多平台分发")
    # 诊断2: KOL策略类型
    if kol_data.get("suspected_count", 0) > 0:
        total_kol = kol_data.get("count", 1)
        ratio = kol_data["suspected_count"] / total_kol
        if ratio > 0.3:
            diagnosis.append(f"KOL策略: 水下为主（疑似{kol_data['suspected_count']}人/{total_kol}人={ratio:.0%}），倾向于隐性口碑传播")
        else:
            diagnosis.append(f"KOL策略: 显性为主，配合少量水下补充")
    else:
        diagnosis.append("KOL策略: 全显性商业合作，未检测到水下操作")
    # 诊断3: 信息密度
    diagnosis.append(f"信息密度: 官方聚焦 {len(core_messages)} 个核心信息点进行传播")
    # 诊断4: 节奏
    time_span = official_data.get("time_span", {})
    if time_span:
        diagnosis.append(f"发布节奏: {time_span.get('start','?')} ~ {time_span.get('end','?')}，集中爆发式")

    # ========== C: 策略结论 ==========
    conclusion = []
    conclusion.append(f"本次「{official_data.get('count', 0)}条官方+{kol_data.get('count', 0)}条KOL」首曝传播的核心策略为：")
    conclusion.append(f"  以「{'、'.join(core_messages[:3])}」为核心卖点")
    if kol_alignment.get("is_highly_aligned"):
        conclusion.append("  KOL传播高度配合官方口径，信息一致性良好")
    else:
        conclusion.append("  KOL传播与官方口径存在偏差，建议核实brief执行情况")
    if kol_data.get("suspected_count", 0) > 0:
        conclusion.append(f"  存在 {kol_data['suspected_count']} 名疑似未披露商单的水下KOL，建议内部复核")

    # ========== I: 行动启示 ==========
    implication = []
    uncovered_words = [g["word"] for g in gap.get("player_only_topics", [])[:5]]
    if uncovered_words:
        implication.append(f"玩家自发关注: {'、'.join(uncovered_words)} — 官方首曝未回应这些关切，建议后续阶段纳入传播规划")
    missed = list(official_words - {kw["word"] for kw in player_data.get("top_keywords", [])[:10]})
    if missed:
        implication.append(f"差异化卖点未穿透: {'、'.join(missed[:3])} — 虽然是官方强调的核心信息，但未在玩家端形成有效认知")
    if kol_data.get("suspected_count", 0) > 0:
        implication.append(f"隐性传播效果需审慎评估 — {kol_data['suspected_count']}名疑似水下KOL需确认是否获得授权及效果")

    # ========== E: 效果验证 ==========
    player_top_words = {kw["word"] for kw in player_data.get("top_keywords", [])[:10]}
    effective_reach = player_top_words & official_words
    effectiveness = round(len(effective_reach) / len(official_words), 3) if official_words else 0
    level = "高" if effectiveness >= 0.6 else ("中" if effectiveness >= 0.3 else "低")

    evaluation = {
        "score": effectiveness,
        "level": level,
        "reached_messages": list(effective_reach),
        "missed_messages": list(official_words - effective_reach),
    }

    return {
        "core_messages": core_messages,
        "observation": observation,
        "diagnosis": diagnosis,
        "conclusion": conclusion,
        "implication": implication,
        "evaluation": evaluation,
    }


# 情感词典
_POSITIVE_WORDS = {
    "好", "棒", "喜欢", "期待", "厉害", "牛", "666", "爱", "支持", "有趣",
    "好看", "酷", "绝", "不错", "顶", "赞", "优秀", "惊艳", "燃", "炸",
    "强", "爽", "帅", "美", "舒服", "激动", "开心", "快乐", "完美",
    "良心", "好评", "吹爆", "激动", "好玩", "不错", "真香", "期待值",
}
_NEGATIVE_WORDS = {
    "差", "烂", "垃圾", "恶心", "无聊", "失望", "骗", "氪金", "氪",
    "圈钱", "抄袭", "辣鸡", "不行", "坑", "后悔", "骗氪", "肝",
    "换皮", "凉", "暴死", "敷衍", "丑", "难", "诈骗", "担心",
    "怀疑", "不敢", "怕", "别又",
}


def _analyze_sentiment(texts: List[str]) -> dict:
    """情感分析：先统计每篇文本的正负情感词数量，基于净得分分类"""
    total_positive = 0
    total_negative = 0
    total_neutral = 0
    all_pos_words = Counter()
    all_neg_words = Counter()

    for text in texts:
        words = _tokenize(text)
        pos_words = [w for w in words if w in _POSITIVE_WORDS]
        neg_words = [w for w in words if w in _NEGATIVE_WORDS]

        # 统计词频
        for w in pos_words:
            all_pos_words[w] += 1
        for w in neg_words:
            all_neg_words[w] += 1

        # 净得分：正面词数 - 负面词数 * 1.5（负面权重更高）
        pos_count = len(pos_words)
        neg_count = len(neg_words)
        score = pos_count - neg_count * 1.5

        if score > 0:
            total_positive += 1
        elif score < 0:
            total_negative += 1
        else:
            total_neutral += 1

    n = len(texts)
    return {
        "positive": total_positive,
        "positive_ratio": round(total_positive / n, 3) if n else 0,
        "negative": total_negative,
        "negative_ratio": round(total_negative / n, 3) if n else 0,
        "neutral": total_neutral,
        "neutral_ratio": round(total_neutral / n, 3) if n else 0,
        "dominant": "positive" if total_positive > total_negative else ("negative" if total_negative > total_positive else "neutral"),
        "top_positive_words": [{"word": w, "count": c} for w, c in all_pos_words.most_common(8)],
        "top_negative_words": [{"word": w, "count": c} for w, c in all_neg_words.most_common(8)],
    }


def _fmt_num(n: int) -> str:
    if n >= 100000000:
        return f"{n / 100000000:.1f}亿"
    if n >= 10000:
        return f"{n / 10000:.1f}万"
    return str(n)
