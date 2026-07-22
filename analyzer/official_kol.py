"""官方内容与传播账号分析。

关键词只用于辅助检索；营销判断基于可解释的传播命题和内容角色。
"""

import re
import html
from typing import List, Dict
from collections import Counter
from config import ScrapedItem, PublisherType, ANALYSIS_CONFIG


# 可解释的营销语义词典。每个命题必须能回溯到原文证据，避免把单个高频词
# 直接包装成“核心卖点”。后续可平滑替换为 embedding/LLM 聚类。
_PROPOSITION_RULES = [
    ("genre_chinese_fantasy", "中式志怪题材", ("中式志怪", "东方志怪", "国风志怪", "志怪")),
    ("genre_horror", "恐怖悬疑氛围", ("恐怖", "惊悚", "悬疑", "诡异", "克苏鲁")),
    ("genre_scifi", "科幻世界观", ("科幻", "未来世界", "太空", "赛博朋克")),
    ("genre_wuxia", "武侠/江湖题材", ("武侠", "江湖", "国风武侠")),
    ("genre_post_apocalypse", "末日生存题材", ("末日", "废土", "灾变", "生存题材")),
    ("gameplay_extraction", "搜打撤/撤离玩法", ("搜打撤", "摸金", "撤离", "夺宝", "搜索撤离")),
    ("gameplay_pvpve", "PvPvE对抗", ("pvpve", "PVPVE", "玩家对抗", "猎杀夺宝")),
    ("gameplay_shooter", "射击战斗", ("射击", "枪战", "战术射击")),
    ("gameplay_open_world", "开放世界探索", ("开放世界", "大世界", "自由探索")),
    ("gameplay_coop", "多人合作体验", ("多人合作", "联机", "组队", "合作玩法")),
    ("risk_reward", "夺宝与损失构成风险回报", ("风险回报", "死亡掉落", "全装掉落", "带出物资", "夺宝", "摸金")),
    ("build_coop", "角色构筑与团队配合", ("职业", "技能搭配", "角色能力", "构筑", "团队配合", "组队配合")),
    ("proof_gameplay", "以实机内容证明产品完成度", ("实机演示", "实机展示", "实机画面", "实机", "试玩")),
    ("proof_trailer", "以PV/预告建立第一印象", ("首曝pv", "PV", "预告片", "先导预告", "首曝视频")),
    ("proof_visual", "以美术与视听品质建立吸引力", ("画面", "美术", "视觉", "建模", "音乐", "音效")),
    ("stage_reveal", "首曝阶段建立品类认知", ("全球首曝", "首曝", "首次曝光")),
    ("stage_test", "测试阶段推动体验与反馈", ("测试招募", "开启测试", "封测", "内测", "公测")),
    ("stage_conversion", "推动预约/关注转化", ("立即预约", "开启预约", "预约", "关注")),
]

_ANGLE_RULES = [
    ("gameplay_explanation", "玩法解析", ("解析", "玩法", "机制", "攻略", "怎么玩")),
    ("hands_on", "实机/试玩体验", ("实机", "试玩", "上手", "体验")),
    ("worldbuilding", "题材与世界观解读", ("题材", "世界观", "背景", "设定", "志怪")),
    ("reaction", "情绪反应与第一印象", ("期待", "震撼", "惊艳", "太帅", "好玩", "首曝")),
    ("comparison", "品类/竞品比较", ("像不像", "对标", "类似", "竞品", "缝合")),
    ("news", "资讯转述", ("公布", "官宣", "新闻", "首曝", "上线")),
]

_PRODUCT_PROFILES = {
    "诡影藏锋": {
        "category": "DAD-like 中式微恐搜打撤",
        "expected_messages": [
            {"id": "genre_chinese_fantasy", "message": "中式志怪的题材差异化", "role": "吸引注意并建立辨识度"},
            {"id": "genre_horror", "message": "微恐/悬疑的体验氛围", "role": "建立情绪预期"},
            {"id": "gameplay_extraction", "message": "搜索—战斗—撤离的核心循环", "role": "让受众准确理解品类"},
            {"id": "gameplay_pvpve", "message": "玩家竞争与环境威胁并存", "role": "解释对抗张力"},
            {"id": "risk_reward", "message": "夺宝收益与死亡损失的风险回报", "role": "解释玩法爽点和长期驱动力"},
            {"id": "build_coop", "message": "角色能力、构筑及组队配合", "role": "回答玩法深度与社交体验"},
        ],
        "audiences": ["DAD/搜打撤核心玩家", "恐怖与中式志怪题材爱好者", "关注国产新品与实机品质的泛游戏用户"],
    },
}

_KOL_ROLE_RULES = [
    ("gameplay_interpreter", "玩法解释者", ("玩法", "搜打撤", "摸金", "撤离", "机制", "解析", "有没有搞头"), "搜打撤/DAD核心及潜在玩家", "把官方素材翻译成品类、循环和可玩性判断"),
    ("experience_witness", "体验见证者", ("试玩", "实机", "体验", "上手", "吓哭", "吓傻"), "重视真实体验和产品完成度的玩家", "用第一人称感受提供官方自述难以替代的可信度"),
    ("genre_storyteller", "题材氛围放大者", ("中式", "志怪", "恐怖", "微恐", "怪物", "san", "法术", "悬疑"), "恐怖、国风、怪谈题材兴趣人群", "将抽象题材转化为怪物、情绪和文化意象"),
    ("third_party_evaluator", "第三方评价者", ("到底如何", "能爆火吗", "有没有搞头", "值不值得", "好玩吗", "如何评价", "网易"), "持观望态度、需要第三方判断的潜在玩家", "提出官方不便自问自答的市场与品质判断"),
    ("meme_amplifier", "梗与情绪扩散者", ("双倍快乐", "法力无边", "逆天", "离谱", "笑死", "整活", "🎉", "☯"), "泛娱乐与轻度游戏人群", "降低理解门槛，用情绪化表达扩大注意力"),
    ("comparison_translator", "品类参照解释者", ("dad", "dark and darker", "像", "对标", "类似", "竞品"), "已有品类认知的核心玩家", "借助已有产品坐标快速说明新品是什么，同时也可能带来同质化风险"),
]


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


def analyze_official(items: List[ScrapedItem], game_name: str = "") -> dict:
    """官方内容分析：
    - 发布时间线
    - 内容类型分布
    - 核心信息点提取（高频关键词）
    """
    if not items:
        return {"count": 0, "message": "未发现官方内容"}

    sorted_items = sorted(items, key=lambda x: x.publish_time)
    texts = [i.title + " " + i.content for i in items]
    keywords = _extract_top_keywords(texts)
    propositions = _extract_semantic_propositions(texts)

    return {
        "count": len(items),
        "time_span": {
            "start": _fmt_ts(sorted_items[0].publish_time),
            "end": _fmt_ts(sorted_items[-1].publish_time),
        },
        "timeline": [
            {
                "time": _fmt_ts(i.publish_time),
                "publish_timestamp": _timestamp(i.publish_time),
                "title": i.title,
                "url": i.url,
                "platform": i.platform.value,
                "interactions": i.interactions,
            }
            for i in sorted_items
        ],
        "top_keywords": keywords,
        "communication_propositions": propositions,
        "product_message_fit": _analyze_product_message_fit(game_name, propositions),
        "content_roles": _classify_content_angles(texts),
        "content_type_breakdown": _content_type_distribution(items),
        "total_interactions": _sum_interactions(items),
    }


def analyze_kol(
    items: List[ScrapedItem],
    official_items: List[ScrapedItem] = None,
    kol_confirmed: List[ScrapedItem] = None,
    kol_suspected: List[ScrapedItem] = None,
) -> dict:
    """传播账号内容分析：
    - 选题方向聚类
    - 话术重合度（与官方信息点对比）
    - KOL影响力分布（含粉丝量+播放量）
    - 区分确认KOL vs 疑似水下KOL
    """
    if not items:
        return {"count": 0, "confirmed_count": 0, "suspected_count": 0, "message": "未发现KOL内容"}

    confirmed = kol_confirmed or []
    suspected = kol_suspected or []

    kol_texts = [i.title + " " + i.content for i in items]
    kol_keywords = _extract_top_keywords(kol_texts)
    kol_propositions = _extract_semantic_propositions(kol_texts)

    official_keywords = set()
    official_propositions = []
    if official_items:
        official_texts = [i.title + " " + i.content for i in official_items]
        official_kw = _extract_top_keywords(official_texts)
        official_keywords = {kw["word"] for kw in official_kw}
        official_propositions = _extract_semantic_propositions(official_texts)

    overlap_keywords = []
    for kw in kol_keywords:
        if kw["word"] in official_keywords:
            overlap_keywords.append(kw)

    overlap_ratio = len(overlap_keywords) / len(kol_keywords) if kol_keywords else 0

    official_ids = {p["id"] for p in official_propositions}
    proposition_alignment = [p for p in kol_propositions if p["id"] in official_ids]
    proposition_ratio = len(proposition_alignment) / len(official_ids) if official_ids else 0

    sorted_by_influence = sorted(items, key=lambda x: sum(x.interactions.values()), reverse=True)
    role_analysis = _analyze_kol_roles(items)
    official_unsuitable = _extract_official_unsuitable_claims(items)
    account_profiles = _build_account_profiles(items)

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
            "publish_timestamp": _timestamp(item.publish_time),
            "publish_time": _fmt_ts(item.publish_time),
        }

    return {
        "count": len(items),
        "confirmed_count": len(confirmed),
        "suspected_count": len(suspected),
        "top_keywords": kol_keywords,
        "communication_propositions": kol_propositions,
        "content_angles": _classify_content_angles(kol_texts),
        "account_content_roles": role_analysis,
        "audience_reach_hypotheses": _aggregate_audiences(role_analysis),
        "official_unsuitable_claims": official_unsuitable,
        "account_profiles": account_profiles,
        "speech_division": _build_speech_division(official_propositions, kol_propositions, official_unsuitable),
        "proposition_alignment_with_official": {
            "aligned": proposition_alignment,
            "coverage_ratio": round(proposition_ratio, 3),
            "note": "表示传播账号覆盖了多少官方传播命题，不代表存在商业合作或brief执行",
        },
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
        "concentration": _interaction_concentration(items),
    }


def _timestamp(value: str) -> float:
    try:
        stamp = float(value)
        return stamp / 1000 if stamp >= 100000000000 else stamp
    except (TypeError, ValueError):
        return 0


def _build_account_profiles(items: List[ScrapedItem]) -> List[Dict]:
    """只根据本次样本生成可观察画像，不推断账号长期定位。"""
    grouped = {}
    for item in items:
        key = item.author_id or item.author
        entry = grouped.setdefault(key, {
            "author": item.author, "author_id": item.author_id,
            "platform": item.platform.value, "followers": item.author_followers,
            "items": [], "views": [],
        })
        entry["followers"] = max(entry["followers"], item.author_followers)
        entry["items"].append(item)
        entry["views"].append(item.work_views or item.interactions.get("views", 0))

    profiles = []
    for entry in grouped.values():
        followers = entry["followers"]
        if followers >= 1000000:
            tier = "头部账号"
        elif followers >= 100000:
            tier = "中腰部账号"
        elif followers > 0:
            tier = "长尾账号"
        else:
            tier = "规模未知"
        roles = _analyze_kol_roles(entry["items"])
        angles = _classify_content_angles([f"{i.title} {i.content}" for i in entry["items"]])
        styles = []
        combined = " ".join(f"{i.title} {i.content}" for i in entry["items"])
        if any(mark in combined for mark in ("？", "?", "到底", "如何", "能不能", "有没有")):
            styles.append("提问/评估式")
        if any(mark in combined for mark in ("！", "!", "吓哭", "逆天", "离谱", "爆火")):
            styles.append("强情绪标题")
        if any(mark in combined.lower() for mark in ("解析", "玩法", "机制", "dad", "搜打撤")):
            styles.append("品类解释式")
        profiles.append({
            "author": entry["author"], "author_id": entry["author_id"],
            "platform": entry["platform"], "scale_tier": tier,
            "followers": followers, "sample_content_count": len(entry["items"]),
            "sample_avg_views": round(sum(entry["views"]) / len(entry["views"])) if entry["views"] else 0,
            "observed_roles": [r["role"] for r in roles],
            "observed_angles": [a["angle"] for a in angles],
            "expression_styles": styles or ["信息转述式"],
            "audience_hypotheses": list(dict.fromkeys(r["audience_hypothesis"] for r in roles)),
            "evidence": [{"title": i.title, "url": i.url} for i in entry["items"][:3]],
            "scope_note": "画像仅基于本次抓取内容，不代表账号长期属性",
        })
    return sorted(profiles, key=lambda x: (x["followers"], x["sample_avg_views"]), reverse=True)


def _build_speech_division(official_props, account_props, supplements) -> dict:
    official_map = {p["id"]: p for p in official_props}
    account_map = {p["id"]: p for p in account_props}
    shared = official_map.keys() & account_map.keys()
    account_only = account_map.keys() - official_map.keys()
    return {
        "official_defines": [p["proposition"] for p in official_props],
        "accounts_reinforce": [official_map[key]["proposition"] for key in shared],
        "accounts_add": [account_map[key]["proposition"] for key in account_only],
        "accounts_translate_or_validate": [
            {"type": item["claim_type"], "value": item["communication_value"], "evidence": item["evidence_samples"]}
            for item in supplements
        ],
        "interpretation": "官方负责定义可控事实与第一层认知；传播账号主要承担玩家语言翻译、主观体验证明、评价与扩散。",
    }


def _analyze_product_message_fit(game_name: str, propositions: List[Dict]) -> dict:
    profile = _PRODUCT_PROFILES.get(game_name)
    if not profile:
        return {
            "status": "缺少产品属性基线",
            "category": "未知",
            "covered": [], "missing": [],
            "note": "未配置该产品的品类与应答框架，暂不判断信息取舍是否合理",
        }
    observed = {p["id"]: p for p in propositions}
    covered, missing = [], []
    for expected in profile["expected_messages"]:
        result = dict(expected)
        if expected["id"] in observed:
            result["evidence"] = observed[expected["id"]].get("evidence_samples", [])
            result["coverage_ratio"] = observed[expected["id"]].get("coverage_ratio", 0)
            covered.append(result)
        else:
            missing.append(result)
    positioning_count = sum(x["id"].startswith("genre_") for x in covered)
    gameplay_count = sum(x["id"].startswith("gameplay_") or x["id"] in ("risk_reward", "build_coop") for x in covered)
    return {
        "status": "已对照产品属性",
        "category": profile["category"],
        "expected_audiences": profile["audiences"],
        "covered": covered,
        "missing": missing,
        "balance": {
            "positioning_messages": positioning_count,
            "gameplay_messages": gameplay_count,
            "diagnosis": "题材/氛围表达强于玩法解释" if positioning_count > gameplay_count else "题材与玩法均有表达",
        },
        "note": "缺失表示当前官方公开样本未明确表达，不等同于产品本身不具备该特征",
    }


def _analyze_kol_roles(items: List[ScrapedItem]) -> List[Dict]:
    roles = []
    for role_id, label, triggers, audience, contribution in _KOL_ROLE_RULES:
        matched = []
        authors = set()
        for item in items:
            text = f"{item.title} {item.content}".lower()
            hits = [t for t in triggers if t.lower() in text]
            if hits:
                matched.append({
                    "author": item.author, "title": html.unescape(item.title), "url": item.url,
                    "matched_phrases": hits[:4],
                })
                authors.add(item.author)
        if matched:
            roles.append({
                "id": role_id, "role": label, "content_count": len(matched),
                "author_count": len(authors), "audience_hypothesis": audience,
                "communication_contribution": contribution,
                "evidence_samples": matched[:3],
            })
    return sorted(roles, key=lambda r: r["content_count"], reverse=True)


def _aggregate_audiences(roles: List[Dict]) -> List[Dict]:
    result = {}
    for role in roles:
        audience = role["audience_hypothesis"]
        entry = result.setdefault(audience, {"audience": audience, "supporting_roles": [], "content_count": 0})
        entry["supporting_roles"].append(role["role"])
        entry["content_count"] += role["content_count"]
    return sorted(result.values(), key=lambda x: x["content_count"], reverse=True)


def _extract_official_unsuitable_claims(items: List[ScrapedItem]) -> List[Dict]:
    """提取第三方更适合表达的主观体验、评价和市场判断。"""
    rules = [
        ("subjective_experience", "主观体验证明", ("吓哭", "吓傻", "爽", "上头", "好玩"), "第三方体验能为氛围和可玩性提供更可信的感受证据"),
        ("market_judgement", "市场潜力判断", ("能爆火", "有没有搞头", "值不值得", "会火吗"), "官方不适合直接宣称成功，外部评价可以制造讨论并降低受众决策成本"),
        ("critical_question", "质疑与审视", ("到底如何", "像不像", "缝合", "抄袭", "离谱"), "允许传播中出现审视视角，使内容不像单向广告，同时暴露潜在认知风险"),
        ("category_translation", "品类翻译与参照", ("搜打撤", "dad", "dark and darker", "对标", "类似"), "用玩家熟悉的品类语言解释官方可能不便直接使用的竞品坐标"),
    ]
    output = []
    for claim_id, label, triggers, value in rules:
        samples = []
        for item in items:
            text = f"{item.title} {item.content}".lower()
            hits = [t for t in triggers if t.lower() in text]
            if hits:
                samples.append({"author": item.author, "title": html.unescape(item.title), "url": item.url, "matched_phrases": hits})
        if samples:
            output.append({"id": claim_id, "claim_type": label, "communication_value": value, "evidence_samples": samples[:4]})
    return output


def _extract_semantic_propositions(texts: List[str]) -> List[Dict]:
    """从完整语义短语提取传播命题，并保留覆盖率与原文证据。"""
    results = []
    total = len(texts)
    for proposition_id, label, triggers in _PROPOSITION_RULES:
        matched = []
        matched_triggers = Counter()
        for raw in texts:
            clean = re.sub(r"\s+", " ", html.unescape(raw)).strip()
            hits = [trigger for trigger in triggers if trigger.lower() in clean.lower()]
            if hits:
                matched.append(_make_summary(clean, "", 100))
                matched_triggers.update(hits)
        if matched:
            results.append({
                "id": proposition_id,
                "proposition": label,
                "document_count": len(matched),
                "coverage_ratio": round(len(matched) / total, 3) if total else 0,
                "matched_phrases": [w for w, _ in matched_triggers.most_common(4)],
                "evidence_samples": matched[:2],
            })
    return sorted(results, key=lambda p: (p["document_count"], p["coverage_ratio"]), reverse=True)


def _classify_content_angles(texts: List[str]) -> List[Dict]:
    """识别内容承担的传播角色；一条内容可以同时承担多个角色。"""
    total = len(texts)
    angles = []
    for angle_id, label, triggers in _ANGLE_RULES:
        samples = []
        for raw in texts:
            clean = html.unescape(raw)
            if any(trigger.lower() in clean.lower() for trigger in triggers):
                samples.append(_make_summary(clean, "", 100))
        if samples:
            angles.append({
                "id": angle_id,
                "angle": label,
                "document_count": len(samples),
                "coverage_ratio": round(len(samples) / total, 3) if total else 0,
                "evidence_samples": samples[:2],
            })
    return sorted(angles, key=lambda a: a["document_count"], reverse=True)


def _interaction_concentration(items: List[ScrapedItem]) -> dict:
    """衡量传播效果是否依赖少数头部内容。"""
    values = sorted(
        (sum(int(i.interactions.get(k, 0) or 0) for k in ("views", "likes", "comments", "shares")) for i in items),
        reverse=True,
    )
    total = sum(values)
    top1 = values[0] / total if total and values else 0
    top3 = sum(values[:3]) / total if total else 0
    return {
        "top1_share": round(top1, 3),
        "top3_share": round(top3, 3),
        "level": "高" if top1 >= 0.5 else ("中" if top3 >= 0.7 else "低"),
        "note": "集中度高表示总效果更依赖少数头部内容，不等同于整体传播效率高",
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
