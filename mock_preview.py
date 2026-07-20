"""离线生成模拟报告HTML（无需Python环境），直接在浏览器打开即可"""
import os, json

# 直接硬编码模拟数据，绕过Python分析引擎
output_path = os.path.join(os.path.dirname(__file__), "mock_report_preview.html")

html = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>阶段分析报告 - 逆水寒 | #逆水寒首曝</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:#0f1117;color:#e1e4e8;line-height:1.6}
.container{max-width:1200px;margin:0 auto;padding:24px}
.header{text-align:center;padding:48px 0;border-bottom:1px solid #21262d;margin-bottom:32px}
.header h1{font-size:28px;color:#f0f6fc;margin-bottom:8px}
.header .sub{color:#8b949e;font-size:14px}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-bottom:32px}
.metric-card{background:#161b22;border:1px solid #21262d;border-radius:8px;padding:20px}
.metric-card .label{color:#8b949e;font-size:12px;margin-bottom:4px}
.metric-card .value{color:#58a6ff;font-size:32px;font-weight:bold}
.metric-card .unit{color:#8b949e;font-size:14px;margin-left:4px}
.metric-card .subnote{color:#8b949e;font-size:11px;margin-top:4px}
.section{background:#161b22;border:1px solid #21262d;border-radius:8px;padding:24px;margin-bottom:24px}
.section h2{color:#f0f6fc;font-size:18px;margin-bottom:16px;padding-bottom:8px;border-bottom:1px solid #21262d}
.keyword-tag{display:inline-block;background:#1f6feb22;color:#58a6ff;border:1px solid #1f6feb44;border-radius:12px;padding:4px 14px;margin:4px;font-size:13px}
.keyword-tag .count{color:#8b949e;margin-left:4px;font-size:11px}
.keyword-tag.official{background:#23863622;color:#3fb950;border-color:#23863644}
.keyword-tag.player{background:#9e6a0322;color:#d29922;border-color:#9e6a0344}
.keyword-tag.missed{background:#da363322;color:#f85149;border-color:#da363344}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:10px 12px;font-size:13px}
th{color:#8b949e;font-weight:500;border-bottom:1px solid #21262d}
td{border-bottom:1px solid #0d1117}
tr:hover td{background:#1c2128}
a{color:#58a6ff;text-decoration:none}
a:hover{text-decoration:underline}
.conclusions{background:#1a1d24;border-left:3px solid #58a6ff;padding:16px;margin-top:16px;border-radius:0 8px 8px 0}
.conclusions li{margin:8px 0;font-size:14px;color:#c9d1d9}
.conclusions li.warn{color:#f85149}
.bar{display:inline-block;height:8px;border-radius:4px;background:#21262d;min-width:100px}
.bar-fill{height:100%;border-radius:4px}
.bar-fill.high{background:#3fb950}
.bar-fill.mid{background:#d29922}
.bar-fill.low{background:#f85149}
.platform-badge{display:inline-block;padding:1px 8px;border-radius:4px;font-size:11px;margin-right:4px}
.platform-badge.bilibili{background:#fb729922;color:#fb7299}
.platform-badge.douyin{background:#ff005022;color:#ff0050}
.conf-badge{display:inline-block;padding:1px 8px;border-radius:4px;font-size:11px;margin-left:6px}
.conf-badge.confirmed{background:#23863622;color:#3fb950}
.conf-badge.suspected{background:#9e6a0322;color:#d29922}
.flow-diagram{display:flex;align-items:center;justify-content:center;gap:12px;margin-bottom:24px;flex-wrap:wrap}
.flow-step{background:#1a1d24;border:1px solid #30363d;border-radius:8px;padding:8px 16px;font-size:12px;color:#8b949e;text-align:center}
.flow-step.active{color:#58a6ff;border-color:#1f6feb55;background:#1f6feb11}
.flow-arrow{color:#30363d}
.highlight-num{color:#3fb950;font-weight:bold}
.warn-num{color:#f85149;font-weight:bold}
</style>
</head>
<body>
<div class="container">

<div class="header">
<h1>逆水寒 阶段分析报告</h1>
<div class="sub">分析阶段: #逆水寒首曝 | 生成时间: 2026-07-17 12:30</div>
</div>

<div class="flow-diagram">
<div class="flow-step active">输入 Tag</div><span class="flow-arrow">→</span>
<div class="flow-step active">爬取内容</div><span class="flow-arrow">→</span>
<div class="flow-step active">分类标注</div><span class="flow-arrow">→</span>
<div class="flow-step active">四维分析</div><span class="flow-arrow">→</span>
<div class="flow-step active">生成报告</div>
</div>

<!-- ====== 概览指标 ====== -->
<div class="metrics">
<div class="metric-card"><div class="label">总内容数</div><div class="value">13<span class="unit">条</span></div></div>
<div class="metric-card"><div class="label">官方内容</div><div class="value">3<span class="unit">条</span></div></div>
<div class="metric-card">
  <div class="label">KOL内容</div><div class="value">6<span class="unit">条</span></div>
  <div class="subnote">确认 4 | 疑似水下 2</div>
</div>
<div class="metric-card"><div class="label">玩家内容</div><div class="value">6<span class="unit">条</span></div></div>
<div class="metric-card"><div class="label">总覆盖粉丝</div><div class="value">1810<span class="unit">万</span></div></div>
<div class="metric-card"><div class="label">时间跨度</div><div class="value" style="font-size:18px">48h</div></div>
</div>

<!-- ====== 官方内容分析 ====== -->
<div class="section">
<h2>官方内容分析</h2>
<p style="color:#8b949e;margin-bottom:16px">共 <strong>3</strong> 条内容 | 总曝光: <strong>519万</strong> 次 | 互动量: <strong>49.8万</strong></p>

<h3 style="color:#f0f6fc;font-size:14px;margin-bottom:8px">核心信息点</h3>
<div style="margin-bottom:16px">
<span class="keyword-tag official">首曝<span class="count">3</span></span>
<span class="keyword-tag official">逆水寒<span class="count">3</span></span>
<span class="keyword-tag official">江湖<span class="count">2</span></span>
<span class="keyword-tag official">会呼吸<span class="count">2</span></span>
<span class="keyword-tag official">开放世界<span class="count">1</span></span>
<span class="keyword-tag official">武侠<span class="count">1</span></span>
<span class="keyword-tag official">实机<span class="count">1</span></span>
<span class="keyword-tag official">预约<span class="count">1</span></span>
<span class="keyword-tag official">双端互通<span class="count">1</span></span>
<span class="keyword-tag official">自由江湖<span class="count">1</span></span>
</div>

<h3 style="color:#f0f6fc;font-size:14px;margin-bottom:8px">发布节奏时间线</h3>
<table>
<tr><th>时间</th><th>平台</th><th>内容</th><th>互动量</th></tr>
<tr><td>2026-07-10 12:00</td><td><span class="platform-badge bilibili">B站</span></td><td><a href="#">逆水寒 · 首曝PV | 一幅会呼吸的江湖画卷</a></td><td>👁 250万 👍 18万 💬 4.5万</td></tr>
<tr><td>2026-07-10 14:00</td><td><span class="platform-badge douyin">抖音</span></td><td><a href="#">逆水寒首曝！预约现已开启</a></td><td>👁 180万 👍 12万 💬 3.2万</td></tr>
<tr><td>2026-07-12 12:00</td><td><span class="platform-badge bilibili">B站</span></td><td><a href="#">开发者日志：我们为什么要做会呼吸的江湖</a></td><td>👁 89万 👍 7.2万 💬 1.8万</td></tr>
</table>
</div>

<!-- ====== KOL内容分析 ====== -->
<div class="section">
<h2>KOL内容分析</h2>
<p style="color:#8b949e;margin-bottom:16px">
共 <strong>6</strong> 条KOL内容（确认 <strong style="color:#3fb950">4</strong> | 疑似水下 <strong style="color:#d29922">2</strong>） |
总覆盖粉丝: <strong>1760万</strong> | 平均单条播放: <strong>57.7万</strong>
</p>

<h3 style="color:#f0f6fc;font-size:14px;margin-bottom:8px">KOL高频关键词</h3>
<div style="margin-bottom:16px">
<span class="keyword-tag">逆水寒<span class="count">6</span></span>
<span class="keyword-tag">首曝<span class="count">6</span></span>
<span class="keyword-tag">画质<span class="count">3</span></span>
<span class="keyword-tag">实机<span class="count">2</span></span>
<span class="keyword-tag">开放世界<span class="count">2</span></span>
<span class="keyword-tag">战斗<span class="count">2</span></span>
<span class="keyword-tag">技术<span class="count">2</span></span>
<span class="keyword-tag">细节<span class="count">2</span></span>
</div>

<h3 style="color:#f0f6fc;font-size:14px;margin-bottom:8px">与官方信息一致性</h3>
<div style="margin-bottom:16px">
<span>重合度: </span>
<div class="bar" style="width:300px"><div class="bar-fill high" style="width:80%"></div></div>
<span style="margin-left:8px;color:#f0f6fc;font-weight:bold">80%</span>
<span style="color:#8b949e;font-size:12px;margin-left:8px">高度对齐</span>
</div>
<div style="margin-bottom:16px">
<span style="color:#8b949e;font-size:12px">重合关键词: </span>
<span class="keyword-tag official">首曝<span class="count">6</span></span>
<span class="keyword-tag official">逆水寒<span class="count">6</span></span>
<span class="keyword-tag official">开放世界<span class="count">2</span></span>
<span class="keyword-tag official">实机<span class="count">2</span></span>
</div>

<h4 style="color:#3fb950;font-size:13px;margin:16px 0 8px">已确认授意KOL（L1硬信号命中）(4人)</h4>
<table>
<tr><th>#</th><th>作者</th><th>平台</th><th>粉丝量</th><th>本条播放</th><th>互动</th><th>判定信号</th></tr>
<tr>
  <td>1</td><td><a href="#">美术鉴赏家</a></td>
  <td><span class="platform-badge douyin">抖音</span></td>
  <td style="color:#58a6ff">580万</td><td style="color:#d29922">92万</td>
  <td>👁 92万 👍 7.6万 💬 1.8万</td>
  <td style="color:#58a6ff;font-size:11px">平台商业合作标识</td>
</tr>
<tr>
  <td>2</td><td><a href="#">游戏老司机</a></td>
  <td><span class="platform-badge bilibili">B站</span></td>
  <td style="color:#58a6ff">320万</td><td style="color:#d29922">68万</td>
  <td>👁 68万 👍 4.5万 💬 1.2万</td>
  <td style="color:#58a6ff;font-size:11px">平台商业合作标识</td>
</tr>
<tr>
  <td>3</td><td><a href="#">资深游戏测评</a></td>
  <td><span class="platform-badge bilibili">B站</span></td>
  <td style="color:#58a6ff">150万</td><td style="color:#d29922">52万</td>
  <td>👁 52万 👍 3.8万 💬 9500</td>
  <td style="color:#58a6ff;font-size:11px">内容含商单声明关键词</td>
</tr>
<tr>
  <td>4</td><td><a href="#">硬核游戏评测</a></td>
  <td><span class="platform-badge bilibili">B站</span></td>
  <td style="color:#58a6ff">220万</td><td style="color:#d29922">41万</td>
  <td>👁 41万 👍 2.9万 💬 7200</td>
  <td style="color:#58a6ff;font-size:11px">平台商业合作标识</td>
</tr>
</table>

<h4 style="color:#d29922;font-size:13px;margin:16px 0 8px">疑似水下KOL（L2软信号命中）(2人)</h4>
<table>
<tr><th>#</th><th>作者</th><th>平台</th><th>粉丝量</th><th>本条播放</th><th>互动</th><th>判定信号</th></tr>
<tr>
  <td>1</td><td><a href="#">剧情解析君</a></td>
  <td><span class="platform-badge douyin">抖音</span></td>
  <td style="color:#58a6ff">350万</td><td style="color:#d29922">58万</td>
  <td>👁 58万 👍 4.2万 💬 1.1万</td>
  <td style="color:#58a6ff;font-size:11px">高粉账号、爆款作品、节奏同步、话术重合</td>
</tr>
<tr>
  <td>2</td><td><a href="#">独立游戏猎人</a></td>
  <td><span class="platform-badge bilibili">B站</span></td>
  <td style="color:#58a6ff">180万</td><td style="color:#d29922">35万</td>
  <td>👁 35万 👍 2.8万 💬 6500</td>
  <td style="color:#58a6ff;font-size:11px">高粉账号、爆款作品、节奏同步、话术重合</td>
</tr>
</table>
</div>

<!-- ====== 玩家舆论分析 ====== -->
<div class="section">
<h2>玩家舆论分析</h2>
<p style="color:#8b949e;margin-bottom:16px">共 <strong>6</strong> 条玩家内容</p>

<h3 style="color:#f0f6fc;font-size:14px;margin-bottom:8px">玩家热议关键词</h3>
<div style="margin-bottom:16px">
<span class="keyword-tag player">逆水寒<span class="count">6</span></span>
<span class="keyword-tag player">首曝<span class="count">5</span></span>
<span class="keyword-tag player">氪金<span class="count">2</span></span>
<span class="keyword-tag player">画质<span class="count">2</span></span>
<span class="keyword-tag player">期待<span class="count">2</span></span>
<span class="keyword-tag player">武侠<span class="count">2</span></span>
<span class="keyword-tag player">开放世界<span class="count">1</span></span>
<span class="keyword-tag player">诈骗<span class="count">1</span></span>
</div>

<h3 style="color:#f0f6fc;font-size:14px;margin-bottom:8px">关注偏差分析</h3>
<p style="color:#f85149;font-size:12px;margin-bottom:4px">玩家热议但官方未覆盖:</p>
<div style="margin:4px 0 12px">
<span class="keyword-tag missed">氪金<span class="count">2</span></span>
<span class="keyword-tag missed">诈骗<span class="count">1</span></span>
<span class="keyword-tag missed">肝<span class="count">1</span></span>
<span class="keyword-tag missed">播片<span class="count">1</span></span>
</div>
<p style="color:#3fb950;font-size:12px;margin-bottom:4px">与官方信息一致的讨论:</p>
<div style="margin:4px 0 12px">
<span class="keyword-tag official">首曝<span class="count">5</span></span>
<span class="keyword-tag official">画质<span class="count">2</span></span>
<span class="keyword-tag official">开放世界<span class="count">1</span></span>
<span class="keyword-tag official">武侠<span class="count">2</span></span>
</div>

<h3 style="color:#f0f6fc;font-size:14px;margin-bottom:8px">情感分析</h3>
<div style="display:flex;gap:24px">
<div><span style="color:#3fb950">正面: 2 (33%)</span></div>
<div><span style="color:#d29922">中立: 2 (33%)</span></div>
<div><span style="color:#f85149">负面: 2 (33%)</span></div>
</div>
</div>

<!-- ====== 策略分析结论 ====== -->
<div class="section">
<h2>策略分析结论</h2>

<h3 style="color:#f0f6fc;font-size:14px;margin-bottom:8px">官方核心传播信息</h3>
<p style="color:#c9d1d9;margin-bottom:16px">首曝, 逆水寒, 江湖, 开放世界, 实机, 武侠</p>

<h3 style="color:#f0f6fc;font-size:14px;margin-bottom:8px">KOL传播执行评估</h3>
<table style="margin-bottom:16px">
<tr><th>维度</th><th>数据</th><th>评估</th></tr>
<tr><td>KOL参与量</td><td>6人 (L1确认4 + L2疑似2)</td><td style="color:#3fb950">覆盖充分</td></tr>
<tr><td>信息对齐度</td><td>80%</td><td style="color:#3fb950">高度对齐</td></tr>
<tr><td>累计覆盖粉丝</td><td>1760万</td><td style="color:#3fb950">量级可观</td></tr>
<tr><td>水下KOL占比</td><td>33%</td><td style="color:#d29922">存在隐性操作</td></tr>
</table>

<h3 style="color:#f0f6fc;font-size:14px;margin-bottom:8px">策略有效性评分</h3>
<div style="margin-bottom:16px">
<div class="bar" style="width:300px"><div class="bar-fill" style="width:67%;background:#3fb950"></div></div>
<span style="margin-left:8px;color:#f0f6fc;font-weight:bold">67%</span>
<span style="margin-left:8px;color:#8b949e">(高)</span>
</div>
<div style="margin-bottom:16px;font-size:13px">
<div><span style="color:#3fb950">有效触达: </span>首曝、逆水寒、江湖、开放世界、武侠</div>
<div><span style="color:#f85149">未充分触达: </span>实机、双端互通、会呼吸</div>
</div>

<div class="conclusions">
<strong style="color:#f0f6fc">综合结论:</strong>
<ul style="list-style:none;margin-top:8px">
<li>官方核心传播信息点: 首曝, 逆水寒, 江湖, 开放世界, 实机, 武侠</li>
<li>KOL与官方信息对齐度: 80%</li>
<li>玩家舆论与官方意图重合度: 67% (高)</li>
<li class="warn">玩家核心关注"氪金/肝度/诈骗风险"，这些担忧在官方信息中未做回应</li>
<li class="warn">"双端互通""会呼吸的江湖"等特色概念未在玩家端形成有效认知</li>
</ul>
</div>
</div>

<div style="text-align:center;margin-top:32px">
<a href="#" style="color:#8b949e;font-size:13px">← 返回分析页，分析下一个阶段</a>
</div>

</div>
</body>
</html>"""

with open(output_path, "w", encoding="utf-8") as f:
    f.write(html)

print(f"报告已生成: {output_path}")
