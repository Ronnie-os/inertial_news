# 惯性导航产业情报监测（inertial-news-monitor）

依据《惯性导航新闻监测产品设计方案》实现的可运行原型：对白名单内合法公开来源的条目做相关性筛选、事件分类、去重聚类、S/A/B/C 评级，生成日报与周报（Markdown + 自包含 HTML）。纯 Python 标准库，无第三方依赖。

> 当前仓库内的数据源与新闻条目均为**虚构示例占位**（企业、媒体、事件均不指向真实主体），仅用于验证流程；未生成任何真实新闻内容。

## 目录结构

```
inertial-news-monitor/
├── config/
│   ├── sources.json      # 数据源白名单（含合规字段与启用开关）
│   ├── keywords.json     # 核心词/相邻词/事件分类词/影响词
│   ├── entities.json     # 主体别名（用于事件聚类与活跃主体统计）
│   └── companies.json    # 企业档案（100 家真实企业索引 + 4 家演示企业）
├── data/fixtures/sample_items.json   # 虚构演示条目
├── inertial_news/
│   ├── config.py         # 配置加载 + 数据源合规校验（source_problems / fetch_block_reason）
│   ├── store.py          # 本地 JSON 存储（条目、期次、已发布标记）
│   ├── company.py        # 企业名录数据、独立企业页与名录页
│   ├── assets.py         # 内嵌前端脚本（名录分组/搜索、企业详情弹层）
│   ├── ingest/rss.py     # 公开 RSS/Atom 订阅源读取（仅白名单、仅 HTTPS、无登录）
│   ├── ingest/manual.py  # 人工整理/演示条目导入（字段与白名单校验）
│   ├── pipeline/relevance.py  # 相关性、事件分类、影响词、完整度
│   ├── pipeline/rank.py       # 评分与 S/A/B/C 分级（含来源级别封顶）
│   ├── pipeline/cluster.py    # 同一事件聚类去重
│   ├── pipeline/report.py     # 日报/周报窗口筛选与组装
│   └── pipeline/render.py     # Markdown / HTML 渲染
├── tests/test_pipeline.py
├── var/store.json        # 运行时生成
└── reports/              # 运行时生成（daily/、weekly/、companies/）
```

## 快速开始

Windows Git Bash（在 `inertial-news-monitor` 目录下执行，或设置 `PYTHONPATH` 指向该目录）：

```bash
export PYTHONUTF8=1
python -m inertial_news check-sources
python -m inertial_news import data/fixtures/sample_items.json
python -m inertial_news daily  --as-of 2026-12-26T12:00:00+08:00
python -m inertial_news weekly --as-of 2026-12-26T12:00:00+08:00
python -m inertial_news companies
python -m inertial_news status
```

演示结果（已生成于 `reports/`）：
- 日报 `D2026-12-26`：窗口内 10 条 → 领域相关 7 条 → 去重 5 起 → 入选 5 条（S 0 / A 3 / B 2）；
- 周报 `W2026-W52`：窗口内 16 条 → 领域相关 13 条 → 去重 10 起 → 入选 5 条（S 1 / A 3 / B 1），另有 5 起已由日报覆盖不重复计入；
- 企业页 `reports/companies/`：`index.html` 企业名录（100 家国内外企业按名称首字母 A–Z 分组 + 4 家虚构示例企业，支持首字母跳转与关键词/国家/业务标签搜索）+ 每家企业独立页面。日报/周报页头提供「企业名录 · 100 家 →」按钮，条目中的「企业详情 →」可打开公司详情；名录、详情均为报告内嵌弹层（单文件可直接打开，不依赖跨文件相对路径），公司页的「相关动态」可跳回已发布报告与原文。

## 命令

| 命令 | 说明 |
|---|---|
| `check-sources` | 校验白名单内每个来源的合规字段，输出是否可拉取 |
| `fetch` | 仅拉取 `enabled=true` 且通过合规校验的公开 RSS/Atom 源；示例白名单全部关闭，命令会跳过 |
| `import <path>` | 导入人工整理/演示 JSON 条目（校验必填字段、URL 协议、来源白名单） |
| `daily --as-of <ISO8601>` | 生成日报（窗口 = 截止时间前 24h） |
| `weekly --as-of <ISO8601>` | 生成周报（窗口 = 截止时间前 7 天） |
| `companies` | 生成 `reports/companies/` 下各企业详情页与名录索引（`daily`/`weekly` 生成时会自动刷新） |
| `enrich --limit N` | 使用 DeepSeek 为已入库条目生成事实型中文摘要（需 `DEEPSEEK_API_KEY`，未配置则跳过） |
| `status` | 查看本地条目数与已生成期次 |

`--as-of` 省略时取当前时间（UTC+8）。日报生成后会把入选条目标记为已发布，周报据此跳过已覆盖事件（除非聚类中出现新的未发布条目）。

## 规则实现对照

- **内容范围**：必须命中 `core_terms` 中的惯性导航核心词才视为领域相关；仅命中相邻词（北斗、自动驾驶等）或完全无关则剔除。
- **事件分类**：命中关键词按长度计分（标题 ×2、摘要 ×1），最高分即事件类型（融资并购 / 产品发布 / 技术标准 / 订单合作 / 政策 / 业绩人事 / 其他）。
- **优先级评分**：`来源权威权重 + 事件类型权重 + 影响词加分(≤3) + 完整度(≤2)`；权威权重 5→9、4→7、3→5、2→3、1→1；S ≥17、A ≥13、B ≥8，其余 C。来源封顶：权威 2 最高 B，权威 1 固定 C。
- **C 级处理**：在聚类前剔除（含自媒体线索），不进入聚类、不充当佐证来源，仅计数并在报告尾部说明。
- **去重聚类**：同一主体 + 同一事件类型 + 时间差 ≤3 天，且核心对象词有交集或标题 bigram Jaccard ≥0.35 时合并；无主体条目要求 Jaccard ≥0.5。保留权威度最高（同权威取最早）的条目为主来源，其余降为佐证来源。
- **跨期去重**：日报已发布的聚类在周报中剔除并计数；若聚类出现新条目则视为有进展而保留。
- **上限**：日报最多 10 条，其中 S/A 级要闻最多 5 条；周报最多 25 条；超出部分计数为“超出上限未展示”。
- **展示与交付**：日报四节（要闻 / 其他动态 / 本期统计 / 来源与免责），周报六节（概览 / 重点回顾 / 分类板块 / 趋势观察 / 下周关注 / 来源与免责）；同步输出 `.md` 与自包含 `.html`，每条含摘要、分类、公开时间、级别、优先级分、主来源与佐证来源链接。
- **企业名录与详情**：`config/companies.json` 维护 100 家国内外惯性导航相关企业索引（按 `initial` 首字母分组：国外 Honeywell、Northrop Grumman、Safran、Thales、Bosch、STMicroelectronics、TDK InvenSense 等，国内芯动联科、导远电子、北斗星通、航天电子、晨曦航空、华测导航、中航捷锐等）及 4 家虚构演示企业（`demo: true`）。100 家真实企业均补充了业务领域标签与 1–3 项代表性产品/产品线（公开资料整理的通用名称与概述，用于详情页展示，不保证型号与参数实时准确）；演示企业保留完整产品档案。
- **相关动态**：只展示与该企业关联的动态条目（标题、摘要、来源、类型、公开时间）。示例企业（澜川微系统等）展示来自演示条目库、可跳转原文并标注收录报告；100 家真实企业展示 `data/fixtures/company_updates.json` 中的演示动态，每条带「演示样例」徽标且来源写明“示例数据（演示动态·虚构）”，非真实新闻；接入白名单真实新闻源并导入后会自动关联真实条目。不展示其他企业推荐。
- **入口与交互**：报告条目识别出主体后显示「企业名 · 企业详情 →」按钮，点击在报告页内打开详情弹层；日报/周报页头设「企业名录 · 100 家 →」按钮打开完整名录弹层（A–Z 首字母跳转、搜索筛选、点击企业看详情、可返回名录）；企业数据以 JSON 内嵌在页面中，单文件即可使用；`reports/companies/index.html` 为独立名录页，另生成每家企业的独立静态页。企业档案字段：`slug/name/en/initial/country/focus/intro`（演示企业另有 `tagline/founded/location/website/products/note`）。

## 合规设计（代码级约束）

1. **白名单准入**：未登记在 `config/sources.json` 的来源，其条目在导入时被拒绝，在报告窗口内也被计为“来源不在白名单”。
2. **来源合规校验**：`source_problems()` 会拦截 `requires_login`、`bypass_required`、非允许的 `type`（如 `html_scrape`）、未审核条款（`terms_reviewed=false`）、缺少公开依据或授权说明的来源；`fetch_block_reason()` 进一步要求 `enabled=true`。
3. **联网仅限公开订阅源**：`fetch_feed()` 只请求白名单中已启用的 `rss/atom/authorized_api` 的 HTTPS 地址，发送一次普通 GET，不带任何登录凭据，不抓取网页正文，不绕过任何访问控制；失败不重试、不降级。
4. **版权**：报告仅输出摘要（≤280 字）与原文链接，不保存/转载全文；模板固定附内容原则与免责声明。
5. **人工审核位**：`fetch` 仅把条目入库，进入日报前仍由规则筛选；正式发布前建议保留人工复核环节（`--as-of` 便于先出稿后审核）。

## 页面跳转（单文件站点）

`reports/index.html` 是一个内嵌全部内容的 hash 路由单文件站点：首页 `#/`、日报 `#/daily/<期号>`、周报 `#/weekly/<期号>`、企业名录 `#/companies`、企业详情 `#/company/<slug>`。顶部导航（首页 / 日报 / 周报 / 企业名录）、报告里的「企业名录」「企业详情」按钮、名录/详情间的往返链接都在这一个文件内切换，不依赖跨文件相对路径，在 GitHub Pages、本地 file:// 和单文件预览环境均可正常跳转；`reports/daily|weekly/*.html` 与 `reports/companies/*.html` 仍作为可直接访问的独立静态页保留（页面内返回链接指向 `../index.html` 的对应路由）。

## 每周自动更新（GitHub Actions + GitHub Pages）

仓库已内置 `.github/workflows/weekly.yml`：每周一 UTC 00:00（北京时间 08:00）自动执行
`fetch（仅白名单已启用公开源）→ enrich（DeepSeek 摘要，需配置密钥）→ daily → weekly → companies → 生成 reports/index.html → 提交 → 部署 GitHub Pages`，也支持手动 Run workflow。

启用步骤：
1. 将 `inertial-news-monitor/` 作为仓库根目录推送到 GitHub。
2. 仓库 Settings → Secrets and variables → Actions → New repository secret：新增 `DEEPSEEK_API_KEY`（不配置也能运行，只是跳过 AI 摘要）。
3. Settings → Pages → Build and deployment → Source 选择 **GitHub Actions**。注意：GitHub Pages 在免费账号下要求仓库为 **Public**；私有仓库时工作流会跳过 Pages 部署，报告仍会每周提交到 `reports/`。
4. 在 Actions 页手动执行一次 `weekly-update` 验证；之后每周一自动运行。
5. 在 `config/sources.json` 登记并启用真实公开 RSS/Atom 源（须通过 `check-sources`），否则 fetch 阶段全部跳过，不会产生新的真实内容。
6. 访问 `https://<你的用户名>.github.io/<仓库名>/`：站点首页为 `reports/index.html`（最新日报、周报、企业名录与历史期次）。

本地手动：`export DEEPSEEK_API_KEY=...` 后执行 `python -m inertial_news enrich --limit 20`，其余命令不变。DeepSeek 仅基于原文标题与摘要做事实型摘要重写，并校验数字一致性；未配置或调用失败时自动回退为原始摘要。

提示：Actions 运行环境能否访问来源取决于站点可达性与使用条款；不可达或受限的来源会被跳过（不重试、不绕过），页面保留上一版。

## 接入真实来源的步骤

1. 在 `config/sources.json` 新增一条，填写 `type/access/category/authority/url`，补齐 `authorized_evidence` 与 `license_notes`，`terms_reviewed` 仅在人工确认使用条款与 robots 后置 `true`。
2. 先执行 `python -m inertial_news check-sources` 确认通过且显示“可拉取”。
3. 将 `enabled` 改为 `true`，执行 `python -m inertial_news fetch` 验证拉取与解析，再执行 `daily/weekly`。
4. 如需接入经商业授权的 API，将 `type` 设为 `authorized_api`、`access` 设为 `licensed_api`，并在 `fetch_feed` 中按授权方式补充鉴权实现（不得用于抓取未授权页面）。

## 测试

```bash
python -m unittest discover -s tests -v
```

覆盖：来源合规拦截、评级封顶、同事件聚类与不同事件不误合、RSS 解析。

## 当前限制

- 来源白名单与演示数据均为虚构占位（含企业档案 `config/companies.json`），默认不启用任何联网源。
- 企业档案需人工维护（当前未做自动事实抓取）；100 家真实企业为公开资料整理的行业索引（名称、国家/地区、业务领域与概述），未逐一核实最新经营状态、产品型号与官网信息，以企业官方发布为准；报告与公司页仅按名称/别名匹配，不做工商数据校验。
- 摘要直接取来源提供的摘要文本；不启用大模型改写，以免引入事实偏差。
- 暂无定时调度与邮件/群消息推送，交付为本地 Markdown/HTML 文件；接入订阅分发时需沿用同样的来源与免责规范。
- “下周关注提示”未自动抓取事件日历，保留人工补充位。
