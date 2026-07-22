"""唯一报告渲染器：交互页、保存页和下载页共用。"""

import html


def build_full_page(
    game_name: str,
    phase_tag: str,
    official_data: dict,
    kol_data: dict,
    player_data: dict,
    strategy_data: dict,
    gen_time: str,
) -> str:
    """生成已保存报告的独立查看页面（不含输入框，只读）"""
    return _build_report_html(
        game_name, phase_tag, official_data, kol_data, player_data, strategy_data, gen_time
    )


def build_report(
    game_name: str,
    phase_tag: str,
    official_data: dict,
    kol_data: dict,
    player_data: dict,
    strategy_data: dict,
    gen_time: str,
) -> str:
    """生成完整报告HTML（用于下载）"""
    return _build_report_html(
        game_name, phase_tag, official_data, kol_data, player_data, strategy_data, gen_time
    )


def build_report_body(game_name, phase_tag, official_data, kol_data, player_data, strategy_data, gen_time):
    """生成可嵌入交互页的统一报告主体。"""
    off, kol, pl, st = official_data, kol_data, player_data, strategy_data
    total = off.get("count", 0) + kol.get("count", 0) + pl.get("count", 0)
    ts = off.get("time_span", {})
    time_str = f'{ts.get("start", "?")} ~ {ts.get("end", "?")}' if ts else "未知"
    summary = st.get("executive_summary", {})
    return f"""
<div class="report-version">报告结构 {st.get('framework_version', 'legacy')} · {gen_time}</div>
<div class="section executive"><h2>策略分析摘要</h2>
<p class="headline">{_esc(summary.get('one_sentence', '当前证据不足以形成稳定结论'))}</p>
<div class="business-grid">
{_business_card('目标受众', summary.get('target_audience', '证据不足'))}
{_business_card('目标认知', summary.get('desired_perception', '证据不足'))}
{_business_card('传播路径', summary.get('path', '证据不足'))}
{_business_card('效果判断', summary.get('effect_verdict', '证据不足'))}
{_business_card('主要缺口', '、'.join(summary.get('gaps', [])) or '当前未发现明确缺口')}
{_business_card('下一步', summary.get('next_action', '扩大样本后再判断'))}
</div></div>
<div class="metrics">
<div class="metric-card"><div class="lbl">总内容数</div><div class="val">{total}<span class="unit">条</span></div></div>
<div class="metric-card"><div class="lbl">官方内容</div><div class="val">{off.get('count',0)}<span class="unit">条</span></div></div>
<div class="metric-card"><div class="lbl">传播账号内容</div><div class="val">{kol.get('count',0)}<span class="unit">条</span></div></div>
<div class="metric-card"><div class="lbl">玩家内容</div><div class="val">{pl.get('count',0)}<span class="unit">条</span></div></div>
<div class="metric-card"><div class="lbl">账号覆盖粉丝</div><div class="val small">{_fmt_num(kol.get('total_followers',0))}</div></div>
<div class="metric-card"><div class="lbl">时间跨度</div><div class="val small">{time_str}</div></div>
</div>
{_build_information_chain(st.get('information_chain', []))}
{_build_communication_timeline(st.get('communication_timeline', []))}
{_build_account_profiles(kol.get('account_profiles', []))}
{_build_official(off)}
{_build_kol(kol)}
{_build_player(pl)}
{_build_odcie(st)}
"""


def _build_report_html(game_name, phase_tag, off, kol, pl, st, gen_time):
    body = build_report_body(game_name, phase_tag, off, kol, pl, st, gen_time)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>阶段分析报告 - {game_name} | {phase_tag}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:#0f1117;color:#e1e4e8;line-height:1.6}}
.container{{max-width:1200px;margin:0 auto;padding:24px}}
.header{{text-align:center;padding:48px 0;border-bottom:1px solid #21262d;margin-bottom:32px}}
.header h1{{font-size:28px;color:#f0f6fc;margin-bottom:8px}}
.header .sub{{color:#8b949e;font-size:14px}}
.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-bottom:32px}}
.metric-card{{background:#161b22;border:1px solid #21262d;border-radius:8px;padding:20px}}
.metric-card .lbl{{color:#8b949e;font-size:12px;margin-bottom:4px}}
.metric-card .val{{color:#58a6ff;font-size:32px;font-weight:bold}}
.metric-card .unit{{color:#8b949e;font-size:14px;margin-left:4px}}
.metric-card .subnote{{color:#8b949e;font-size:11px;margin-top:4px}}
.section{{background:#161b22;border:1px solid #21262d;border-radius:8px;padding:24px;margin-bottom:24px}}
.section h2{{color:#f0f6fc;font-size:18px;margin-bottom:16px;padding-bottom:8px;border-bottom:1px solid #21262d}}
.section h3{{color:#f0f6fc;font-size:14px;margin:16px 0 8px}}
.section h4{{font-size:13px;margin:16px 0 8px}}
.keyword-tag{{display:inline-block;background:#1f6feb22;color:#58a6ff;border:1px solid #1f6feb44;border-radius:12px;padding:4px 14px;margin:4px;font-size:13px}}
.keyword-tag .count{{color:#8b949e;margin-left:4px;font-size:11px}}
.keyword-tag.official{{background:#23863622;color:#3fb950;border-color:#23863644}}
.keyword-tag.player{{background:#9e6a0322;color:#d29922;border-color:#9e6a0344}}
.keyword-tag.missed{{background:#da363322;color:#f85149;border-color:#da363344}}
table{{width:100%;border-collapse:collapse}}
th,td{{text-align:left;padding:10px 12px;font-size:13px}}
th{{color:#8b949e;font-weight:500;border-bottom:1px solid #21262d}}
td{{border-bottom:1px solid #0d1117}}
tr:hover td{{background:#1c2128}}
a{{color:#58a6ff;text-decoration:none}}
a:hover{{text-decoration:underline}}
.conclusions{{background:#1a1d24;border-left:3px solid #58a6ff;padding:16px;margin-top:16px;border-radius:0 8px 8px 0}}
.conclusions li{{margin:8px 0;font-size:14px;color:#c9d1d9}}
.conclusions li.warn{{color:#f85149}}
.bar{{display:inline-block;height:8px;border-radius:4px;background:#21262d;min-width:100px}}
.bar-fill{{height:100%;border-radius:4px}}
.bar-fill.high{{background:#3fb950}}
.bar-fill.mid{{background:#d29922}}
.bar-fill.low{{background:#f85149}}
.platform-badge{{display:inline-block;padding:1px 8px;border-radius:4px;font-size:11px;margin-right:4px}}
.platform-badge.bilibili{{background:#fb729922;color:#fb7299}}
.platform-badge.douyin{{background:#ff005022;color:#ff0050}}
.report-version{{color:#8b949e;font-size:11px;text-align:right;margin-bottom:8px}}
.headline{{font-size:17px;color:#f0f6fc;line-height:1.8;margin-bottom:16px}}
.business-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}}
.business-card{{background:#0d1117;border:1px solid #30363d;border-radius:6px;padding:12px}}
.business-card strong{{display:block;color:#58a6ff;font-size:12px;margin-bottom:5px}}
.metric-card .val.small{{font-size:20px}}
.evidence-details{{margin-top:5px;font-size:11px;color:#8b949e}}
.evidence-details summary{{cursor:pointer;color:#58a6ff}}
.timeline-event{{display:grid;grid-template-columns:90px 90px 1fr;gap:10px;padding:8px 0;border-bottom:1px solid #21262d;font-size:12px}}
</style></head><body>
<div class="container">
<div class="header"><h1>{game_name} 阶段分析报告</h1><div class="sub">分析阶段: {phase_tag} | 生成时间: {gen_time}</div></div>
{body}
</div></body></html>"""


def _esc(value) -> str:
    return html.escape(str(value or ""), quote=True)


def _business_card(label, value) -> str:
    return f'<div class="business-card"><strong>{_esc(label)}</strong>{_esc(value)}</div>'


def _evidence_details(evidence: dict) -> str:
    groups = []
    for key, label in (("official", "官方"), ("accounts", "传播账号"), ("players", "玩家")):
        samples = evidence.get(key, [])
        if samples:
            formatted = []
            for sample in samples[:3]:
                if isinstance(sample, dict):
                    formatted.append(_esc(sample.get("title") or sample.get("author") or sample))
                else:
                    formatted.append(_esc(sample))
            groups.append(f'<strong>{label}：</strong>{"；".join(formatted)}')
    return f'<details class="evidence-details"><summary>查看结论证据</summary>{"<br>".join(groups) or "暂无原文证据"}</details>'


def _build_information_chain(rows: list) -> str:
    if not rows:
        return '<div class="section"><h2>信息传递链路</h2><p>证据不足</p></div>'
    body = "".join(
        f'<tr><td>{_esc(row.get("message"))}</td><td>{_esc(row.get("official"))}</td>'
        f'<td>{_esc(row.get("accounts"))}</td><td>{_esc(row.get("players"))}</td>'
        f'<td>{_esc(row.get("status"))}{_evidence_details(row.get("evidence", {}))}</td></tr>'
        for row in rows
    )
    return f'<div class="section"><h2>产品信息如何被传递</h2><table><tr><th>应传达/实际命题</th><th>官方</th><th>传播账号</th><th>玩家</th><th>判断</th></tr>{body}</table></div>'


def _build_communication_timeline(events: list) -> str:
    if not events:
        return '<div class="section"><h2>传播时间线</h2><p>缺少可用发布时间</p></div>'
    rows = "".join(
        f'<div class="timeline-event"><span>{_esc(e.get("time"))}<br>{_esc(e.get("relative_time"))}</span>'
        f'<strong>{_esc(e.get("source_label"))}</strong><span><a href="{_esc(e.get("url","#"))}" target="_blank">{_esc(e.get("title"))}</a> {_esc(e.get("author",""))}</span></div>'
        for e in events
    )
    return f'<div class="section"><h2>官方动作 → 账号扩散 → 玩家响应</h2>{rows}</div>'


def _build_account_profiles(profiles: list) -> str:
    if not profiles:
        return '<div class="section"><h2>传播账号画像</h2><p>样本不足</p></div>'
    rows = "".join(
        f'<tr><td>{_esc(p.get("author"))}<br><span style="font-size:10px;color:#8b949e">{_esc(p.get("scope_note"))}</span></td>'
        f'<td>{_esc(p.get("scale_tier"))}<br>{_fmt_num(p.get("followers",0))}粉</td>'
        f'<td>{"、".join(_esc(x) for x in p.get("observed_roles",[])) or "—"}</td>'
        f'<td>{"、".join(_esc(x) for x in p.get("expression_styles",[]))}</td>'
        f'<td>{"、".join(_esc(x) for x in p.get("audience_hypotheses",[])) or "证据不足"}</td>'
        f'<td>{_evidence_details({"accounts":[x.get("title","") for x in p.get("evidence",[])]})}</td></tr>'
        for p in profiles[:20]
    )
    return f'<div class="section"><h2>为什么可能选择这些传播账号</h2><p style="color:#8b949e;font-size:11px">画像仅基于本次抓取样本，用于解释账号组合承担的传播功能。</p><table><tr><th>账号</th><th>规模</th><th>样本角色</th><th>表达方式</th><th>可能受众</th><th>证据</th></tr>{rows}</table></div>'


def _build_official(off: dict) -> str:
    if not off.get("count"):
        return '<div class="section"><h2>官方内容分析</h2><p style="color:#8b949e">未发现官方内容</p></div>'
    keywords = " ".join(
        f'<span class="keyword-tag official">{kw["word"]}<span class="count">{kw["count"]}</span></span>'
        for kw in off.get("top_keywords", [])[:10]
    )
    timeline = "".join(
        f'<tr><td>{t.get("time","?")}</td><td><span class="platform-badge {t.get("platform","")}">{t.get("platform","")}</span></td><td><a href="{t.get("url","#")}" target="_blank">{(t.get("title","")[:45])}</a></td><td style="font-size:12px">👁{_fmt_num(t.get("interactions",{}).get("views",0))} 👍{_fmt_num(t.get("interactions",{}).get("likes",0))}</td></tr>'
        for t in off.get("timeline", [])[:10]
    )
    interactions = off.get("total_interactions", {})
    propositions = _render_propositions(off.get("communication_propositions", []))
    return f"""<div class="section"><h2>官方内容分析</h2>
<p style="color:#8b949e;margin-bottom:12px">共 <strong>{off.get("count")}</strong> 条 | 总曝光 <strong>{_fmt_num(interactions.get("views",0))}</strong></p>
<h3>传播命题（基于完整语义）</h3>{propositions or '<p style="color:#8b949e">未识别到稳定传播命题</p>'}
<details><summary style="color:#8b949e;cursor:pointer">辅助高频词</summary><div style="margin:8px 0 16px">{keywords}</div></details>
<h3>发布时间线</h3><table><tr><th>时间</th><th>平台</th><th>内容</th><th>互动</th></tr>{timeline}</table></div>"""


def _build_kol(kol: dict) -> str:
    if not kol.get("count"):
        return '<div class="section"><h2>传播账号内容分析</h2><p style="color:#8b949e">未发现相关传播账号内容</p></div>'

    keywords = " ".join(
        f'<span class="keyword-tag">{kw["word"]}<span class="count">{kw["count"]}</span></span>'
        for kw in kol.get("top_keywords", [])[:10]
    )
    alignment = kol.get("proposition_alignment_with_official", {})
    overlap_ratio = alignment.get("coverage_ratio", 0)
    rows = ""
    for i, k in enumerate(kol.get("top_kols", [])[:10]):
        summary = (k.get("content_summary") or k.get("title", ""))[:60]
        rows += f'<tr><td>{i+1}</td><td><a href="{k.get("url","#")}" target="_blank">{k.get("author","?")}</a></td><td><span class="platform-badge {k.get("platform","")}">{k.get("platform","")}</span></td><td>{_fmt_num(k.get("author_followers",0))}</td><td>{_fmt_num(k.get("work_views",0))}</td><td style="font-size:11px;color:#c9d1d9;max-width:260px">{summary}</td></tr>'

    roles = "".join(
        f'<div style="margin:8px 0;padding:10px;background:#161b22;border-radius:4px"><strong>{r.get("role","")}</strong>（{r.get("content_count",0)}条/{r.get("author_count",0)}位作者）<br><span style="font-size:12px;color:#8b949e">可能受众：{r.get("audience_hypothesis","")}<br>传播贡献：{r.get("communication_contribution","")}<br>证据：{"；".join(e.get("author","")+"《"+e.get("title","")+"》" for e in r.get("evidence_samples",[]))}</span></div>'
        for r in kol.get("account_content_roles", [])
    )
    supplements = "".join(
        f'<div style="margin:6px 0"><strong>{c.get("claim_type","")}</strong>：{c.get("communication_value","")}<br><span style="font-size:11px;color:#8b949e">{"；".join(e.get("author","")+"《"+e.get("title","")+"》" for e in c.get("evidence_samples",[]))}</span></div>'
        for c in kol.get("official_unsuitable_claims", [])
    )
    return f"""<div class="section"><h2>传播账号内容分析</h2>
<p style="color:#8b949e;margin-bottom:12px">共 <strong>{kol.get("count")}</strong> 条 | 覆盖粉丝 <strong>{_fmt_num(kol.get("total_followers",0))}</strong> | 均播放 <strong>{_fmt_num(kol.get("avg_work_views",0))}</strong><br><span style="font-size:11px">仅分析公开传播行为，不判断账号是否接受商业合作。</span></p>
<h3>传播命题</h3>{_render_propositions(kol.get("communication_propositions", []))}
<h3>账号内容角色与受众</h3>{roles or '样本不足'}
<h3>官方不适合直接表达、由传播账号补充的话</h3>{supplements or '未识别到明确补充'}
<h3>官方命题复现率</h3><p><strong>{overlap_ratio:.0%}</strong> <span style="font-size:12px;color:#8b949e">{alignment.get("note", "")}</span></p>
<details><summary style="color:#8b949e;cursor:pointer">辅助高频词</summary><div style="margin:8px 0">{keywords}</div></details>
<h3>代表性传播内容</h3><table><tr><th>#</th><th>作者</th><th>平台</th><th>粉丝量</th><th>播放</th><th>内容摘要</th></tr>{rows}</table>
</div>"""


def _build_player(pl: dict) -> str:
    if not pl.get("count"):
        return '<div class="section"><h2>玩家舆论分析</h2><p style="color:#8b949e">未发现玩家内容</p></div>'
    gap = pl.get("attention_gap", {})
    sentiment = pl.get("sentiment", {})
    player_kw = " ".join(
        f'<span class="keyword-tag player">{kw["word"]}<span class="count">{kw["count"]}</span></span>'
        for kw in pl.get("top_keywords", [])[:10]
    )
    uncovered = " ".join(
        f'<span class="keyword-tag missed">{t["word"]}<span class="count">{t["count"]}</span></span>'
        for t in gap.get("player_only_topics", [])[:10]
    )
    covered = " ".join(
        f'<span class="keyword-tag official">{t["word"]}<span class="count">{t["count"]}</span></span>'
        for t in gap.get("aligned_topics", [])[:10]
    )
    pos_words = " ".join(
        f'<span class="keyword-tag official">{w["word"]}({w["count"]})</span>'
        for w in sentiment.get("top_positive_words", [])[:8]
    )
    neg_words = " ".join(
        f'<span class="keyword-tag missed">{w["word"]}({w["count"]})</span>'
        for w in sentiment.get("top_negative_words", [])[:8]
    )
    discussion = _render_propositions(pl.get("discussion_propositions", []))
    return f"""<div class="section"><h2>玩家舆论分析</h2>
<p style="color:#8b949e;margin-bottom:12px">共 <strong>{pl.get("count")}</strong> 条玩家内容</p>
<h3>玩家讨论命题</h3>{discussion or '<p style="color:#8b949e">未识别到稳定讨论命题</p>'}
<h3>热议关键词</h3><div style="margin-bottom:16px">{player_kw}</div>
<h3>情感分析</h3>
<div style="display:flex;gap:24px;margin-bottom:8px">
<span style="color:#3fb950">正面: {sentiment.get("positive",0)} ({sentiment.get("positive_ratio",0):.0%})</span>
<span style="color:#d29922">中性: {sentiment.get("neutral",0)} ({sentiment.get("neutral_ratio",0):.0%})</span>
<span style="color:#f85149">负面: {sentiment.get("negative",0)} ({sentiment.get("negative_ratio",0):.0%})</span>
</div>
<div style="font-size:12px;margin:4px 0"><span style="color:#3fb950">正面词: </span>{pos_words or '—'}</div>
<div style="font-size:12px;margin:4px 0"><span style="color:#f85149">负面词: </span>{neg_words or '—'}</div>
<h3>关注偏差</h3>
<div style="margin:4px 0"><span style="color:#f85149;font-size:12px">玩家热议但官方未覆盖:</span><div>{uncovered or '—'}</div></div>
<div style="margin:4px 0"><span style="color:#3fb950;font-size:12px">与官方信息一致:</span><div>{covered or '—'}</div></div>
</div>"""


def _render_propositions(propositions: list) -> str:
    cards = []
    for p in propositions[:8]:
        samples = "；".join(
            _esc(sample.get("title") if isinstance(sample, dict) else sample)
            for sample in p.get("evidence_samples", [])[:2]
        )
        cards.append(
            f'<div style="margin:6px 0;padding:8px;background:#161b22;border-radius:4px">'
            f'<strong style="color:#c9d1d9">{p.get("proposition", "")}</strong> '
            f'<span style="color:#8b949e;font-size:11px">覆盖 {p.get("coverage_ratio", 0):.0%}，'
            f'命中短语：{", ".join(p.get("matched_phrases", []))}</span>'
            f'<div style="color:#8b949e;font-size:11px;margin-top:3px">证据：{samples}</div></div>'
        )
    return "".join(cards)


def _build_odcie(st: dict) -> str:
    if not st:
        return ""
    obs = st.get("observation", {})
    eval_data = st.get("evaluation", {})
    logic = st.get("marketing_logic", {})
    dimensions = eval_data.get("dimensions", [])

    return f"""<div class="section"><h2>ODCIE 策略分析</h2>

<h3 style="color:#58a6ff">O — 现象观察</h3>
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;margin-bottom:16px">
<div><strong style="color:#c9d1d9;font-size:12px">官方动作</strong><div style="font-size:12px;color:#8b949e;margin-top:4px">内容{obs.get("官方动作",{}).get("内容数量","?")}条<br>核心信息: {", ".join(st.get("core_messages",[]))}<br>曝光: {obs.get("官方动作",{}).get("总曝光","?")}</div></div>
<div><strong style="color:#c9d1d9;font-size:12px">传播账号</strong><div style="font-size:12px;color:#8b949e;margin-top:4px">内容{obs.get("传播账号",{}).get("内容数量","?")}条<br>视角: {", ".join(obs.get("传播账号",{}).get("内容视角",[]))}<br>命题复现: {", ".join(obs.get("传播账号",{}).get("复现官方命题",[])) or "—"}</div></div>
<div><strong style="color:#c9d1d9;font-size:12px">玩家反馈</strong><div style="font-size:12px;color:#8b949e;margin-top:4px">内容{obs.get("玩家反馈",{}).get("玩家内容数","?")}条<br>正面{obs.get("玩家反馈",{}).get("正面占比","?")} 负面{obs.get("玩家反馈",{}).get("负面占比","?")}<br>关注: {", ".join(obs.get("玩家反馈",{}).get("未覆盖热议词",[]))}</div></div>
</div>

<h3 style="color:#d29922">D — 策略诊断</h3>
{''.join(f'<p style="color:#c9d1d9;font-size:13px;margin:4px 0">{d}</p>' for d in st.get("diagnosis",[]))}

<h3 style="color:#3fb950">C — 策略结论</h3>
<div style="padding:10px;background:#161b22;border-radius:4px;margin-bottom:10px"><strong>营销逻辑</strong><br>目标：{logic.get("marketing_objective", "—")}<br>目标受众：{logic.get("target_audience_hypothesis", "—")}<br>目标认知：{logic.get("desired_perception", "—")}<br>目标规模假设：{logic.get("intended_scale_hypothesis", "—")}<br><span style="font-size:11px;color:#8b949e">{logic.get("scale_evidence", "")}</span><br>说服路径：{logic.get("persuasion_path", "—")}<br>扩散机制：{logic.get("distribution_mechanism", "—")}</div>
<div style="padding:10px;background:#161b22;border-radius:4px;margin-bottom:10px"><strong>KOL/传播账号在路径中的作用</strong><br>{logic.get("kol_path_role", "—")}<br><strong>信息缺口：</strong>{logic.get("message_gap", "—")}</div>
{''.join(f'<p style="color:#c9d1d9;font-size:13px;margin:4px 0">{c}</p>' for c in st.get("conclusion",[]))}

<h3 style="color:#f85149">I — 行动启示</h3>
{''.join(f'<p style="color:#c9d1d9;font-size:13px;margin:4px 0">{i}</p>' for i in st.get("implication",[]))}

<h3 style="color:#58a6ff">E — 效果验证</h3>
<p style="font-weight:bold;color:#f0f6fc">结论：{eval_data.get("verdict", "证据不足")}</p>
<table><tr><th>验证维度</th><th>状态</th><th>证据</th><th>解释</th></tr>{''.join(f'<tr><td>{d.get("dimension","")}</td><td>{d.get("status","")}</td><td style="font-size:11px">{d.get("evidence","")}</td><td style="font-size:11px;color:#8b949e">{d.get("interpretation","")}</td></tr>' for d in dimensions)}</table>
</div>"""


def _fmt_num(n: int) -> str:
    if not n:
        return "0"
    if n >= 100000000:
        return f"{n / 100000000:.1f}亿"
    if n >= 10000:
        return f"{n / 10000:.1f}万"
    return str(n)
