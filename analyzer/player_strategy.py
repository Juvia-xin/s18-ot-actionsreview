"""玩家响应分析 + 证据化 ODCIE 策略反推。"""

from typing import List, Dict
from collections import Counter
from config import ScrapedItem
from analyzer.official_kol import (
    _extract_top_keywords, _tokenize, _sum_interactions,
    _extract_semantic_propositions, _classify_content_angles,
)


def analyze_player(items: List[ScrapedItem], official_keywords: List[str] = None) -> dict:
    if not items:
        return {"count": 0, "message": "未发现玩家内容"}

    player_texts = [i.title + " " + i.content for i in items]
    player_keywords = _extract_top_keywords(player_texts)
    propositions = _extract_semantic_propositions(player_texts)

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

    sentiment = _analyze_sentiment(player_texts)

    return {
        "count": len(items),
        "top_keywords": player_keywords,
        "discussion_propositions": propositions,
        "discussion_angles": _classify_content_angles(player_texts),
        "proposition_response": _analyze_proposition_response(player_texts, propositions),
        "attention_gap": {
            "player_only_topics": uncovered[:15],
            "aligned_topics": covered[:15],
            "gap_ratio": round(len(uncovered) / len(attention_gap), 3) if attention_gap else 0,
        },
        "sentiment": sentiment,
        "total_interactions": _sum_interactions(items),
        "timeline": _build_player_timeline(items),
    }


def _build_player_timeline(items: List[ScrapedItem]) -> List[dict]:
    events = []
    for item in sorted(items, key=lambda x: _as_timestamp(x.publish_time))[:30]:
        events.append({
            "publish_timestamp": _as_timestamp(item.publish_time),
            "time": _display_time(item.publish_time), "title": item.title,
            "author": item.author, "url": item.url, "source": "player",
        })
    return events


def _as_timestamp(value) -> float:
    try:
        stamp = float(value)
        return stamp / 1000 if stamp >= 100000000000 else stamp
    except (TypeError, ValueError):
        return 0


def _display_time(value) -> str:
    try:
        return __import__("datetime").datetime.fromtimestamp(_as_timestamp(value)).strftime("%m-%d %H:%M")
    except (ValueError, OSError):
        return "?"


def analyze_strategy(official_data: dict, kol_data: dict, player_data: dict) -> dict:
    """把 ODCIE 从模板结论改为“事实 → 假设 → 营销逻辑 → 验证 → 行动”。"""
    official_props = official_data.get("communication_propositions", [])
    account_props = kol_data.get("communication_propositions", [])
    player_props = player_data.get("discussion_propositions", [])
    official_ids = {p["id"] for p in official_props}
    account_ids = {p["id"] for p in account_props}
    player_ids = {p["id"] for p in player_props}
    core_messages = [p["proposition"] for p in official_props[:6]]

    platforms = Counter(t.get("platform", "未知") for t in official_data.get("timeline", []))
    shared_account = official_ids & account_ids
    reached = official_ids & player_ids
    missed = official_ids - player_ids
    concentration = kol_data.get("concentration", {})
    product_fit = official_data.get("product_message_fit", {})

    observation = {
        "官方动作": {
            "内容数量": official_data.get("count", 0),
            "传播命题": core_messages,
            "内容角色": [a["angle"] for a in official_data.get("content_roles", [])[:4]],
            "样本覆盖平台": dict(platforms),
            "样本总播放": _fmt_num(official_data.get("total_interactions", {}).get("views", 0)),
            "产品属性对照": product_fit.get("balance", {}).get("diagnosis", product_fit.get("status", "未判断")),
        },
        "传播账号": {
            "内容数量": kol_data.get("count", 0),
            "内容视角": [a["angle"] for a in kol_data.get("content_angles", [])[:4]],
            "复现官方命题": [_prop_label(pid, official_props) for pid in shared_account],
            "头部集中度": concentration.get("level", "证据不足"),
            "Top1互动贡献": f"{concentration.get('top1_share', 0):.0%}",
            "角色分工": [r["role"] for r in kol_data.get("account_content_roles", [])],
            "补充官方话语": [c["claim_type"] for c in kol_data.get("official_unsuitable_claims", [])],
        },
        "玩家响应": {
            "内容数量": player_data.get("count", 0),
            "形成讨论的命题": [p["proposition"] for p in player_props[:6]],
            "正面表达占比": f"{player_data.get('sentiment', {}).get('positive_ratio', 0):.0%}",
            "负面表达占比": f"{player_data.get('sentiment', {}).get('negative_ratio', 0):.0%}",
            "说明": "情感比例来自词典命中，仅作为方向信号，不等同于整体口碑",
        },
        "data_scope": {
            "platforms": list(platforms.keys()),
            "limitations": [
                "当前样本不能证明传播账号与品牌存在商业合作",
                "缺少竞品/历史基线时，绝对播放量不能直接判断效率高低",
                "玩家情感为词典信号，需结合原文复核",
            ],
        },
    }

    hypotheses = _build_strategy_hypotheses(
        official_props, account_props, player_props,
        official_data, kol_data,
    )
    diagnosis = [
        f"{h['hypothesis']}（置信度：{h['confidence']}）— {h['reasoning']}"
        for h in hypotheses
    ] or ["现有样本不足以形成稳定的营销策略假设"]

    marketing_logic = _build_marketing_logic(official_props, official_data, account_data=kol_data)
    conclusion = [
        f"营销目标假设：{marketing_logic['marketing_objective']}",
        f"核心认知：{marketing_logic['desired_perception']}",
        f"说服路径：{marketing_logic['persuasion_path']}",
        f"扩散机制：{marketing_logic['distribution_mechanism']}",
    ]

    evaluation = _evaluate_effect(
        official_props, account_props, player_props,
        official_data, kol_data, player_data,
    )
    implication = _build_implications(official_props, player_props, evaluation)
    communication_timeline = _build_communication_timeline(official_data, kol_data, player_data)
    information_chain = _build_information_chain(official_data, kol_data, player_data)
    executive_summary = _build_executive_summary(marketing_logic, evaluation, information_chain)

    return {
        "framework_version": "ODCIE-2.1-business",
        "executive_summary": executive_summary,
        "core_messages": core_messages,
        "observation": observation,
        "strategy_hypotheses": hypotheses,
        "diagnosis": diagnosis,
        "marketing_logic": marketing_logic,
        "conclusion": conclusion,
        "implication": implication,
        "evaluation": evaluation,
        "information_chain": information_chain,
        "communication_timeline": communication_timeline,
    }


def _build_information_chain(official_data, account_data, player_data):
    official = {p["id"]: p for p in official_data.get("communication_propositions", [])}
    accounts = {p["id"]: p for p in account_data.get("communication_propositions", [])}
    players = {p["id"]: p for p in player_data.get("discussion_propositions", [])}
    expected = official_data.get("product_message_fit", {}).get("covered", []) + official_data.get("product_message_fit", {}).get("missing", [])
    expected_map = {p["id"]: p for p in expected}
    all_ids = list(dict.fromkeys(list(expected_map) + list(official) + list(accounts) + list(players)))
    rows = []
    for prop_id in all_ids:
        label = (expected_map.get(prop_id, {}).get("message") or official.get(prop_id, {}).get("proposition")
                 or accounts.get(prop_id, {}).get("proposition") or players.get(prop_id, {}).get("proposition") or prop_id)
        rows.append({
            "id": prop_id, "message": label,
            "expected_role": expected_map.get(prop_id, {}).get("role", "样本中自然形成的命题"),
            "official": "明确表达" if prop_id in official else "未明确表达",
            "accounts": "强化/解释" if prop_id in accounts and prop_id in official else ("新增补充" if prop_id in accounts else "未覆盖"),
            "players": "已形成讨论" if prop_id in players else "未形成稳定讨论",
            "status": ("形成认知链路" if prop_id in official and prop_id in players else
                       "账号补充但玩家未稳定接收" if prop_id in accounts else
                       "官方表达但尚未穿透" if prop_id in official else "信息缺口"),
            "evidence": {
                "official": official.get(prop_id, {}).get("evidence_samples", []),
                "accounts": accounts.get(prop_id, {}).get("evidence_samples", []),
                "players": players.get(prop_id, {}).get("evidence_samples", []),
            },
        })
    return rows


def _build_communication_timeline(official_data, account_data, player_data):
    events = []
    for item in official_data.get("timeline", []):
        events.append({**item, "source": "official", "source_label": "官方动作"})
    for item in account_data.get("top_kols", []):
        events.append({
            "publish_timestamp": item.get("publish_timestamp", 0), "time": item.get("publish_time", "?"),
            "title": item.get("title", ""), "author": item.get("author", ""), "url": item.get("url", ""),
            "source": "account", "source_label": "传播账号",
        })
    for item in player_data.get("timeline", []):
        events.append({**item, "source_label": "玩家响应"})
    events = [event for event in events if event.get("publish_timestamp")]
    events.sort(key=lambda x: x["publish_timestamp"])
    if events:
        origin = events[0]["publish_timestamp"]
        for event in events:
            hours = (event["publish_timestamp"] - origin) / 3600
            event["relative_time"] = "起点" if hours < 0.5 else f"+{hours:.1f}小时"
    return events[:50]


def _build_executive_summary(logic, evaluation, information_chain):
    gaps = [row["message"] for row in information_chain if row["status"] == "信息缺口"]
    reached = [row["message"] for row in information_chain if row["status"] == "形成认知链路"]
    return {
        "one_sentence": f"{logic.get('marketing_objective', '当前传播目标不明确')}；通过{logic.get('distribution_mechanism', '现有内容路径')}推进。",
        "target_audience": logic.get("target_audience_hypothesis", "证据不足"),
        "desired_perception": logic.get("desired_perception", "证据不足"),
        "path": logic.get("persuasion_path", "证据不足"),
        "effect_verdict": evaluation.get("verdict", "证据不足"),
        "reached": reached,
        "gaps": gaps,
        "next_action": f"优先补足{'、'.join(gaps[:3])}" if gaps else "继续用具体产品证据深化已形成认知",
    }


def _analyze_proposition_response(texts: List[str], propositions: List[dict]) -> List[dict]:
    results = []
    for prop in propositions:
        phrases = prop.get("matched_phrases", [])
        matched = [t for t in texts if any(p.lower() in t.lower() for p in phrases)]
        sentiment = _analyze_sentiment(matched)
        results.append({
            "id": prop["id"], "proposition": prop["proposition"],
            "document_count": len(matched), "sentiment_signal": sentiment,
            "evidence_samples": prop.get("evidence_samples", []),
        })
    return results


def _prop_label(prop_id: str, props: List[dict]) -> str:
    return next((p["proposition"] for p in props if p["id"] == prop_id), prop_id)


def _confidence(support_count: int, counter_count: int = 0) -> str:
    net = support_count - counter_count
    return "高" if net >= 3 else ("中" if net >= 1 else "低")


def _build_strategy_hypotheses(official_props, account_props, player_props, official_data, kol_data):
    hypotheses = []
    official_ids = {p["id"] for p in official_props}
    account_ids = {p["id"] for p in account_props}
    player_ids = {p["id"] for p in player_props}

    positioning = [p for p in official_props if p["id"].startswith(("genre_", "gameplay_"))]
    if positioning:
        lead = positioning[0]
        support = [f"官方内容反复表达“{lead['proposition']}”（覆盖{lead['coverage_ratio']:.0%}）"]
        if lead["id"] in account_ids:
            support.append("传播账号内容复现该命题")
        counter = [] if lead["id"] in player_ids else ["玩家讨论样本尚未稳定复现该命题"]
        hypotheses.append({
            "hypothesis": f"以“{lead['proposition']}”建立产品差异化认知",
            "supporting_evidence": support, "counter_evidence": counter,
            "alternative_explanations": ["该表述也可能只是产品事实描述，不能单凭词频证明其为投放brief"],
            "confidence": _confidence(len(support), len(counter)),
            "reasoning": "官方表达集中，且跨传播主体复现时，更符合主动建立认知的行为特征",
        })

    proof = next((p for p in official_props if p["id"] == "proof_gameplay"), None)
    if proof:
        support = [f"实机证明类内容覆盖官方样本的{proof['coverage_ratio']:.0%}"]
        if "proof_gameplay" in account_ids:
            support.append("传播账号继续通过实机/试玩视角提供理解入口")
        counter = [] if "proof_gameplay" in player_ids else ["玩家端尚未形成明显的实机品质讨论"]
        hypotheses.append({
            "hypothesis": "用实机内容降低新产品首曝阶段的信任成本",
            "supporting_evidence": support, "counter_evidence": counter,
            "alternative_explanations": ["实机可能只是首曝素材形态，并不必然代表信任建设策略"],
            "confidence": _confidence(len(support), len(counter)),
            "reasoning": "首曝阶段主动提供可验证的产品画面，通常承担从概念吸引到品质证明的说服作用",
        })

    shared = official_ids & account_ids
    if kol_data.get("count", 0) and shared:
        concentration = kol_data.get("concentration", {})
        hypotheses.append({
            "hypothesis": "通过外部内容视角扩展官方信息的解释与触达",
            "supporting_evidence": [
                f"{kol_data.get('count', 0)}条传播账号内容参与扩散",
                f"复现{len(shared)}个官方传播命题",
            ],
            "counter_evidence": (["效果较依赖少数头部内容"] if concentration.get("level") == "高" else []),
            "alternative_explanations": ["无法从公开内容确认这些账号由品牌主动投放，也可能包含自然跟进"],
            "confidence": "中",
            "reasoning": "可确认的是信息扩散行为，不能进一步推断商业合作关系",
        })
    product_fit = official_data.get("product_message_fit", {})
    balance = product_fit.get("balance", {})
    if product_fit.get("status") == "已对照产品属性":
        missing = product_fit.get("missing", [])
        support = [
            f"产品属于“{product_fit.get('category')}”",
            f"官方样本中的信息结构表现为：{balance.get('diagnosis', '未判断')}",
        ]
        hypotheses.insert(0, {
            "hypothesis": "首曝优先用题材与氛围降低新品认知门槛，再由外部内容补充玩法解释",
            "supporting_evidence": support + ([f"传播账号角色包含：{'、'.join(r['role'] for r in kol_data.get('account_content_roles', [])[:3])}"] if kol_data.get("account_content_roles") else []),
            "counter_evidence": ([f"官方未明确覆盖：{'、'.join(x['message'] for x in missing[:4])}"] if missing else []),
            "alternative_explanations": ["也可能是首曝素材本身不足以展示完整玩法，而非有意分阶段释放信息"],
            "confidence": "中",
            "reasoning": "题材信息更容易建立第一眼辨识度，但若玩法循环长期缺席，会造成受众只记住氛围、不理解产品怎么玩",
        })
    return hypotheses


def _build_marketing_logic(official_props, official_data, account_data):
    labels = [p["proposition"] for p in official_props]
    stage = "首曝阶段建立基础认知" if any(p["id"] == "stage_reveal" for p in official_props) else "在当前传播阶段建立或强化产品认知"
    positioning = [p["proposition"] for p in official_props if p["id"].startswith(("genre_", "gameplay_"))][:3]
    proof = [p["proposition"] for p in official_props if p["id"].startswith("proof_")][:2]
    angles = [a["angle"] for a in account_data.get("content_angles", [])[:3]]
    product_fit = official_data.get("product_message_fit", {})
    audiences = product_fit.get("expected_audiences", [])
    roles = account_data.get("account_content_roles", [])
    unsuitable = account_data.get("official_unsuitable_claims", [])
    missing = product_fit.get("missing", [])
    account_count = account_data.get("count", 0)
    follower_reach = account_data.get("total_followers", 0)
    role_ids = {r.get("id") for r in roles}
    if account_count >= 15 and follower_reach >= 10000000 and role_ids & {"meme_amplifier", "genre_storyteller", "third_party_evaluator"}:
        scale_hypothesis = "不只触达搜打撤核心玩家，而是借题材、情绪与第三方评价向泛游戏圈层破圈"
    elif account_count >= 6:
        scale_hypothesis = "在多个内容视角中建立品类认知，目标更接近圈层扩散而非单点曝光"
    else:
        scale_hypothesis = "当前传播账号样本较少，更像核心圈层验证；无法判断是否追求大规模破圈"
    return {
        "business_stage": stage,
        "marketing_objective": f"{stage}，优先回答“这是什么、为什么值得关注”",
        "target_audience_hypothesis": "、".join(audiences) if audiences else "对相关题材或玩法感兴趣、但尚未形成产品认知的潜在玩家",
        "intended_scale_hypothesis": scale_hypothesis,
        "scale_evidence": f"公开样本包含{account_count}条传播账号内容、账号粉丝合计{_fmt_num(follower_reach)}；粉丝合计存在重复受众，不能等同于净触达",
        "desired_perception": "、".join(positioning) if positioning else "当前样本不足以识别清晰的差异化认知",
        "proof_assets": proof or ["未识别到明确的产品证明素材"],
        "persuasion_path": f"先以{'、'.join(positioning) if positioning else '产品概念'}吸引注意，再以{'、'.join(proof) if proof else '具体内容'}降低理解与信任成本",
        "distribution_mechanism": f"官方用可控素材定义第一层认知；传播账号以{'、'.join(r['role'] for r in roles[:4]) if roles else ('、'.join(angles) if angles else '不同内容视角')}进行翻译、评价和扩散；是否为付费投放无法由当前数据确认",
        "kol_path_role": f"主要补充{'、'.join(c['claim_type'] for c in unsuitable) if unsuitable else '第三方体验与解释'}，覆盖官方不适合直接自证的主观感受、市场判断和品类参照",
        "message_gap": "、".join(x["message"] for x in missing) if missing else "当前产品基线内未发现明显缺失",
        "expected_audience_response": "从知道产品，进一步形成题材/玩法认知并产生讨论或期待",
    }


def _evaluate_effect(official_props, account_props, player_props, official_data, kol_data, player_data):
    if not any((official_data.get("count", 0), kol_data.get("count", 0), player_data.get("count", 0))):
        return {
            "verdict": "证据不足", "dimensions": [],
            "reached_propositions": [], "missed_propositions": [],
            "score": None, "level": "不使用单一总分",
        }
    official_ids = {p["id"] for p in official_props}
    account_ids = {p["id"] for p in account_props}
    player_ids = {p["id"] for p in player_props}
    reached = official_ids & player_ids
    missed = official_ids - player_ids
    concentration = kol_data.get("concentration", {})
    sentiment = player_data.get("sentiment", {})

    dimensions = [
        {
            "dimension": "触达规模", "status": "证据不足",
            "evidence": f"样本记录官方播放{_fmt_num(official_data.get('total_interactions', {}).get('views', 0))}、传播账号播放{_fmt_num(kol_data.get('total_interactions', {}).get('views', 0))}",
            "interpretation": "缺少竞品、历史同期或平台基线，暂不判断规模优劣",
        },
        {
            "dimension": "信息扩散", "status": "已形成" if official_ids & account_ids else "未观察到",
            "evidence": f"传播账号复现{len(official_ids & account_ids)}/{len(official_ids) or 0}个官方传播命题",
            "interpretation": "表示信息跨主体出现，不代表商业合作或执行质量",
        },
        {
            "dimension": "玩家认知穿透", "status": "已形成" if reached else "尚未形成",
            "evidence": f"玩家讨论复现{len(reached)}/{len(official_ids) or 0}个官方传播命题",
            "interpretation": f"已穿透：{'、'.join(_prop_label(x, official_props) for x in reached) or '无'}；未穿透：{'、'.join(_prop_label(x, official_props) for x in missed) or '无'}",
        },
        {
            "dimension": "情绪接受", "status": "方向性信号",
            "evidence": f"正面词典命中{sentiment.get('positive_ratio', 0):.0%}，负面词典命中{sentiment.get('negative_ratio', 0):.0%}",
            "interpretation": "只能说明显性情绪词方向，不能替代语境级口碑判断",
        },
        {
            "dimension": "传播结构健康度", "status": "需关注" if concentration.get("level") == "高" else "相对分散",
            "evidence": f"Top1内容贡献{concentration.get('top1_share', 0):.0%}，Top3贡献{concentration.get('top3_share', 0):.0%}",
            "interpretation": "头部集中时，整体结果对少数内容依赖更强",
        },
    ]
    assessable = [d for d in dimensions if d["status"] not in ("证据不足", "方向性信号")]
    positive = sum(d["status"] in ("已形成", "相对分散") for d in assessable)
    if not assessable:
        verdict = "证据不足"
    elif positive == len(assessable):
        verdict = "当前可验证环节有效，但仍缺少基线判断整体效率"
    elif positive:
        verdict = "部分有效：已产生传播或认知结果，同时存在结构性不足"
    else:
        verdict = "当前样本未观察到明确有效结果"
    return {
        "verdict": verdict,
        "dimensions": dimensions,
        "reached_propositions": [_prop_label(x, official_props) for x in reached],
        "missed_propositions": [_prop_label(x, official_props) for x in missed],
        "score": None,
        "level": "不使用单一总分",
    }


def _build_implications(official_props, player_props, evaluation):
    implications = []
    reached = evaluation.get("reached_propositions", [])
    missed = evaluation.get("missed_propositions", [])
    if reached:
        implications.append(f"减少对已形成认知命题（{'、'.join(reached[:3])}）的机械重复，下一阶段转向更具体的产品证明或转化动作")
    if missed:
        implications.append(f"对尚未穿透的命题（{'、'.join(missed[:3])}），优先检查表达是否过于抽象，并用实机片段、机制拆解或对比证据重新解释")
    player_only = [p["proposition"] for p in player_props if p["id"] not in {o["id"] for o in official_props}]
    if player_only:
        implications.append(f"玩家自发形成了“{'、'.join(player_only[:3])}”等讨论，应抽样复核其具体语境，再决定承接还是纠偏")
    if not implications:
        implications.append("当前语义证据不足，建议先扩大有效样本并人工复核代表性原文，再制定传播调整动作")
    return implications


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
