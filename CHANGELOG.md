# v1.0 开发日志 — 2026-07-20

## 今日完成

### 初始架构搭建
- FastAPI 主入口 `main.py`，包含 `/api/analyze`、`/api/save`、`GET /api/reports`、`/report/{id}` 四个端点
- 前端 `index_template.html` 交互式分析表单 + 报告渲染 + 历史记录列表
- `config.py` 核心数据模型（ScrapedItem、PublisherType、KOLConfidence 等）
- 分析引擎：`analyzer/official_kol.py`（官方+KOL内容分析）、`analyzer/player_strategy.py`（玩家舆论 + ODCIE策略反推）
- 报告构建器：`reporter/builder.py` 生成完整 HTML 报告

### B站真实环境跑测 & Bug修复
1. **URL解析**：用户粘贴B站话题链接时，完整URL被当作搜索词 → 新增 `parse_phase_tag()` 提取 topic_name
2. **内容兜底**：B站搜索API返回的 description 经常为空 → 空时用 title 作为 content
3. **官方号检测**：原先只匹配含"官方"的作者名 → 改为三级匹配（官号mid精确 > 游戏名直等 > 官方+游戏名），并集成 `竞品官号整理 URL.md` 中的 9 款产品 B站 mid
4. **中文分词**：简易分词器产生"https""com""BV"等无意义词 → 接入 jieba 分词 + HTML实体清理 + URL碎片过滤 + 停用词增强
5. **时间戳展示**：Unix秒数 → `MM-DD HH:MM` 可读格式
6. **KOL相关性过滤**：搜索API返回的无关视频被误判为KOL → 增加 game_name 标题/内容匹配过滤
7. **KOL内容摘要**：表格新增"内容摘要"列，基于标题+描述生成
8. **保存报告失败**：URL中的 `:` 导致 Windows 文件名非法 → 修复字符替换链

### KOL两级分类器
- L1硬信号：平台商业合作标识、商单关键词（合作/推广/感谢邀请等）
- L2软信号：高粉账号(8万+) + 爆款播放(4万+) + 与官方节奏同步 + 话术重合 → ≥3项标为疑似水下KOL

### ODCIE策略反推框架
- Observation → 现象收集（官方/KOL/玩家三维）
- Diagnosis → 策略诊断（平台策略/KOL类型/信息密度/发布节奏）
- Conclusion → 策略结论
- Implication → 行动启示
- Evaluation → 效果验证（评分 0-1）

### 部署
- 内网地址：`http://10.107.9.118:8080/`
- `0.0.0.0:8080` 监听，无需额外配置即可内网访问

## 待办
- [ ] 抖音平台抓取（Playwright方案已有框架，需调试稳定）
- [ ] KOL L1信号增强：B站搜索API缺少 coop_mark，需补充详情页解析
- [ ] 更多竞品官号 mid 数据补充
- [ ] 报告持久化稳定性（并发保存、异常处理）
