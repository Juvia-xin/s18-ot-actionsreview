"""报告构建器：输出函数供 main.py 调用"""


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


def _build_report_html(game_name, phase_tag, off, kol, pl, st, gen_time):
    total = off.get("count", 0) + kol.get("count", 0) + pl.get("count", 0)
    ts = off.get("time_span", {})
    time_str = f'{ts.get("start", "?")} ~ {ts.get("end", "?")}' if ts else "未知"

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
</style></head><body>
<div class="container">
<div class="header"><h1>{game_name} 阶段分析报告</h1><div class="sub">分析阶段: {phase_tag} | 生成时间: {gen_time}</div></div>

<div class="metrics">
<div class="metric-card"><div class="lbl">总内容数</div><div class="val">{total}<span class="unit">条</span></div></div>
<div class="metric-card"><div class="lbl">官方内容</div><div class="val">{off.get("count", 0)}<span class="unit">条</span></div></div>
<div class="metric-card"><div class="lbl">KOL内容</div><div class="val">{kol.get("count", 0)}<span class="unit">条</span></div><div class="subnote">确认 {kol.get("confirmed_count", 0)} | 疑似水下 {kol.get("suspected_count", 0)}</div></div>
<div class="metric-card"><div class="lbl">玩家内容</div><div class="val">{pl.get("count", 0)}<span class="unit">条</span></div></div>
<div class="metric-card"><div class="lbl">KOL覆盖粉丝</div><div class="val" style="font-size:22px">{_fmt_num(kol.get("total_followers", 0))}</div></div>
<div class="metric-card"><div class="lbl">时间跨度</div><div class="val" style="font-size:18px">{time_str}</div></div>
</div>

{_build_official(off)}
{_build_kol(kol)}
{_build_player(pl)}
{_build_odcie(st)}

</div></body></html>"""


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
    return f"""<div class="section"><h2>官方内容分析</h2>
<p style="color:#8b949e;margin-bottom:12px">共 <strong>{off.get("count")}</strong> 条 | 总曝光 <strong>{_fmt_num(interactions.get("views",0))}</strong></p>
<h3>核心信息点</h3><div style="margin-bottom:16px">{keywords}</div>
<h3>发布时间线</h3><table><tr><th>时间</th><th>平台</th><th>内容</th><th>互动</th></tr>{timeline}</table></div>"""


def _build_kol(kol: dict) -> str:
    if not kol.get("count"):
        return '<div class="section"><h2>KOL内容分析</h2><p style="color:#8b949e">未发现KOL内容</p></div>'

    keywords = " ".join(
        f'<span class="keyword-tag">{kw["word"]}<span class="count">{kw["count"]}</span></span>'
        for kw in kol.get("top_keywords", [])[:10]
    )
    overlap = kol.get("message_overlap_with_official", {})
    overlap_ratio = overlap.get("overlap_ratio", 0)
    bar_class = "high" if overlap_ratio >= 0.6 else ("mid" if overlap_ratio >= 0.3 else "low")

    confirmed_rows = ""
    for i, k in enumerate(kol.get("confirmed_kols", [])[:10]):
        summary = (k.get("content_summary") or k.get("title", ""))[:60]
        confirmed_rows += f'<tr><td>{i+1}</td><td><a href="{k.get("url","#")}" target="_blank">{k.get("author","?")}</a></td><td><span class="platform-badge {k.get("platform","")}">{k.get("platform","")}</span></td><td style="color:#58a6ff">{_fmt_num(k.get("author_followers",0))}</td><td style="color:#d29922">{_fmt_num(k.get("work_views",0))}</td><td style="font-size:12px">👍{_fmt_num(k.get("interactions",{}).get("likes",0))}</td><td style="color:#3fb950;font-size:11px">{",".join(k.get("kol_signals",[]))}</td><td style="font-size:11px;color:#c9d1d9;max-width:200px">{summary}</td></tr>'

    suspected_rows = ""
    for i, k in enumerate(kol.get("suspected_kols", [])[:10]):
        summary = (k.get("content_summary") or k.get("title", ""))[:60]
        suspected_rows += f'<tr><td>{i+1}</td><td><a href="{k.get("url","#")}" target="_blank">{k.get("author","?")}</a></td><td><span class="platform-badge {k.get("platform","")}">{k.get("platform","")}</span></td><td style="color:#58a6ff">{_fmt_num(k.get("author_followers",0))}</td><td style="color:#d29922">{_fmt_num(k.get("work_views",0))}</td><td style="font-size:12px">👍{_fmt_num(k.get("interactions",{}).get("likes",0))}</td><td style="color:#d29922;font-size:11px">{",".join(k.get("kol_signals",[]))}</td><td style="font-size:11px;color:#c9d1d9;max-width:200px">{summary}</td></tr>'

    return f"""<div class="section"><h2>KOL内容分析</h2>
<p style="color:#8b949e;margin-bottom:12px">共 <strong>{kol.get("count")}</strong> 条（确认 <strong style="color:#3fb950">{kol.get("confirmed_count")}</strong> | 疑似水下 <strong style="color:#d29922">{kol.get("suspected_count")}</strong>）| 覆盖粉丝 <strong>{_fmt_num(kol.get("total_followers",0))}</strong> | 均播放 <strong>{_fmt_num(kol.get("avg_work_views",0))}</strong></p>
<h3>KOL关键词</h3><div style="margin-bottom:16px">{keywords}</div>
<h3>信息对齐度</h3><div style="margin-bottom:16px"><div class="bar" style="width:300px"><div class="bar-fill {bar_class}" style="width:{int(overlap_ratio*100)}%"></div></div><span style="margin-left:8px;font-weight:bold">{overlap_ratio:.0%}</span><span style="color:#8b949e;font-size:12px;margin-left:8px">{'✅ 高度对齐' if overlap.get('is_highly_aligned') else '⚠️ 一致性偏低'}</span></div>
    {'''<h4 style="color:#3fb950">✅ 确认授意KOL</h4><table><tr><th>#</th><th>作者</th><th>平台</th><th style="color:#58a6ff">粉丝量</th><th style="color:#d29922">本条播放</th><th>互动</th><th>信号</th><th>内容摘要</th></tr>''' + confirmed_rows + '</table>' if confirmed_rows else ''}
    {'''<h4 style="color:#d29922;margin-top:16px">🔍 疑似水下KOL</h4><table><tr><th>#</th><th>作者</th><th>平台</th><th style="color:#58a6ff">粉丝量</th><th style="color:#d29922">本条播放</th><th>互动</th><th>信号</th><th>内容摘要</th></tr>''' + suspected_rows + '</table>' if suspected_rows else ''}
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
    return f"""<div class="section"><h2>玩家舆论分析</h2>
<p style="color:#8b949e;margin-bottom:12px">共 <strong>{pl.get("count")}</strong> 条玩家内容</p>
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


def _build_odcie(st: dict) -> str:
    if not st:
        return ""
    obs = st.get("observation", {})
    eval_data = st.get("evaluation", {})
    score = eval_data.get("score", 0)
    bar_class = "high" if score >= 0.6 else ("mid" if score >= 0.3 else "low")

    return f"""<div class="section"><h2>ODCIE 策略分析</h2>

<h3 style="color:#58a6ff">O — 现象观察</h3>
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;margin-bottom:16px">
<div><strong style="color:#c9d1d9;font-size:12px">官方动作</strong><div style="font-size:12px;color:#8b949e;margin-top:4px">内容{obs.get("官方动作",{}).get("内容数量","?")}条<br>核心信息: {", ".join(st.get("core_messages",[]))}<br>曝光: {obs.get("官方动作",{}).get("总曝光","?")}</div></div>
<div><strong style="color:#c9d1d9;font-size:12px">KOL生态</strong><div style="font-size:12px;color:#8b949e;margin-top:4px">确认{obs.get("KOL生态",{}).get("确认KOL","?")}人 疑似{obs.get("KOL生态",{}).get("疑似水下KOL","?")}人<br>覆盖{obs.get("KOL生态",{}).get("总覆盖粉丝","?")}粉丝<br>对齐度 {obs.get("KOL生态",{}).get("信息对齐度","?")}</div></div>
<div><strong style="color:#c9d1d9;font-size:12px">玩家反馈</strong><div style="font-size:12px;color:#8b949e;margin-top:4px">内容{obs.get("玩家反馈",{}).get("玩家内容数","?")}条<br>正面{obs.get("玩家反馈",{}).get("正面占比","?")} 负面{obs.get("玩家反馈",{}).get("负面占比","?")}<br>关注: {", ".join(obs.get("玩家反馈",{}).get("未覆盖热议词",[]))}</div></div>
</div>

<h3 style="color:#d29922">D — 策略诊断</h3>
{''.join(f'<p style="color:#c9d1d9;font-size:13px;margin:4px 0">{d}</p>' for d in st.get("diagnosis",[]))}

<h3 style="color:#3fb950">C — 策略结论</h3>
{''.join(f'<p style="color:#c9d1d9;font-size:13px;margin:4px 0">{c}</p>' for c in st.get("conclusion",[]))}

<h3 style="color:#f85149">I — 行动启示</h3>
{''.join(f'<p style="color:#c9d1d9;font-size:13px;margin:4px 0">{i}</p>' for i in st.get("implication",[]))}

<h3 style="color:#58a6ff">E — 效果验证</h3>
<div style="margin:8px 0"><div class="bar" style="width:300px"><div class="bar-fill {bar_class}" style="width:{int(score*100)}%"></div></div>
<span style="margin-left:8px;font-weight:bold">{score:.0%}</span> ({eval_data.get("level","?")})</div>
<p style="font-size:12px;color:#8b949e">✅ 有效触达: {", ".join(eval_data.get("reached_messages",[])) or '—'}</p>
<p style="font-size:12px;color:#8b949e">❌ 未触达: {", ".join(eval_data.get("missed_messages",[])) or '—'}</p>
</div>"""


def _fmt_num(n: int) -> str:
    if not n:
        return "0"
    if n >= 100000000:
        return f"{n / 100000000:.1f}亿"
    if n >= 10000:
        return f"{n / 10000:.1f}万"
    return str(n)
