# SDNU Wiki 资料问答开发记录

## 2026-12-29 · P3 五个板块和统一采集

按调整后的阶段安排，P3 优先完成网站前端和采集。首页、学科竞赛、保研招生、导师实习、课程资料和 CCF 会议可在 [本地预览](http://127.0.0.1:5173/#/) 浏览。新增 4 条竞赛、3 条导师与实习、3 条会议记录。原有 4 条保研通知及 4 门课程的 9 份资料保留原文。站内搜索覆盖五个板块，问答继续沿用 P2 的课程和通知范围。未接入外部模型，未设置后台定时任务，未更新公网。

- `make feed-preview` 实测 10 个公开来源均成功，独立快照含 20 个去重后的详情或主页，其中包含已收录的链接。另校验本地课程目录。试采和发布命令见 [README](../../README.md)，试采日志在 `work/p3/trial.log`。
- 7 项采集测试、30 项问答与发布测试、11 项 TypeScript 时钟样例通过。静态版及启用问答版均构建成功。浏览器分组 `reader`、`notices`、`portal` 在 1440 和 390 像素宽度通过，包含多赛道截止、AoE 换算、日历、收藏、原文、撤稿和停服后的阅读。见 `work/p3/validation.log` 与 `work/p3/` 下的截图。

## 2026-12-29 · P2 通知规则、版本与失效

在 `26478bc` 和本地 P0、P1 改动上继续，未提交、未推送。P2.1–P2.4 已通过本地验收。保留原有 4 条历史通知、9 份课程资料、人工审稿流程和备案号。没有访问线上服务器或真实采集栏目。未调用外部模型，无调用费用。

### 实现与数据

- `src/noticeClock.ts` 和 `rag/notice_clock.py` 共用 [11 个时钟样例](../../eval/fixtures/notice-clock.json)。问答根据服务器北京时间分别判断报名和材料截止。栏目检查限 36 小时，人工核对限 7 天，距截止 48 小时内收紧至 24 小时。只有日期、缺失、来源失败、超时、待复核或冲突时限制肯定答复。
- `scripts/feed.py`、`rag/live.py`、`rag/cli.py` 增加发布锁、风险标志、已审修订区间、按时点查询、撤稿和幂等恢复。扩展字段可选，保留同网址 id，跨链接使用人工核实的活动标识和替代关系。原字段与新增字段已做往返测试。存量记录首次观察时记为第一版，未向前推算。
- `rag/index.py` 生成带 SHA-256 校验的 SQLite 快照，验证后原子切换 `current`，保留前一版。首次构建将本地 `catalog.sqlite` 和 `manifest.json` 更新为指向当前包的链接。`work/rag-dev/state.sqlite` 和 `live/` 独立于搜索包，保留并备份。原站公开 JSON 未做迁移。
- `rag/retrieval.py`、`rag/api.py` 使用最新授权、撤稿和已审版本，读前读后比对，变化时重查一次，不一致时暂停返回。活动年、发布年与毕业届别分别筛选。`src/Ask.vue`、`src/ask.css`、`src/rag/client.ts`、`src/App.vue` 和 `src/library.ts` 展示状态、出处和版本，重新进入问答时重查，清除旧答案。
- `Makefile`、`requirements-rag.lock`、`scripts/rag-dev.mjs`、`tests_rag/`、`tests_e2e/` 提供离线回放和双端浏览器验证。测试用临时目录、模拟学院网页与时钟，执行真实的采集解析、发布、查询和前端操作。未审合成标记在公开文件、检索输入、版本库、接口、页面和测试日志中均未检出。当前没有生成模型，生成输入和工具链验证留到后续阶段。

### 验收与演示

macOS、Node 24.14.1、Python 3.14.3、SQLite 3.50.4 + FTS5。下列一次性命令均退出 0，最终 0 失败、0 跳过。报告在 `work/rag-dev/p2/validation.log`，浏览器截图在同一目录。采集测试中的三条栏目检查失败来自超时模拟。

| 命令 | 实测结果 |
|---|---|
| `.venv/bin/python -m unittest discover -s tests -v` | 原采集 3 项通过。 |
| `make rag-build-local`、`make sync-live` | 17 份记录、34 个片段，重复同步不增加代次。 |
| `make rag-test GROUP=notices` | Python 30 项通过，含 P1 的 15 项。另跑 TypeScript 时钟 11 项，与 Python 逐项一致。 |
| `make rag-smoke CASE=udp`、`make rag-smoke CASE=historic-notice` | 返回 28 字节及正确小节。4 条历史通知均已结束。 |
| `make rag-replay CASE=extension` | 待审时只见 6 月 10 日 17:00 和待复核，发布后不重建索引即见 6 月 15 日 17:00 与版本 2。 |
| `make rag-replay CASE=withdraw` | 撤稿后返回空，重新激活旧索引仍为空。 |
| `make rag-replay CASE=publish-interrupted` | 在替换公开文件后模拟写入中断，查询暂停，连续两次同步后只有一条新修订。 |
| `npm run build`、`VITE_RAG_ENABLED=true npm run build -- --outDir work/rag-dev/preview-dist` | 两种构建及类型检查通过。 |
| `make rag-e2e GROUP=reader`、`make rag-e2e GROUP=notices` | 1440、390 两种宽度均通过。验证引用、导航、停服降级、待审、延期、冲突并列、人工替代和撤稿后详情与问答均不可见。 |

回归清单中 T01、T02、T04、F01、K01 通过。U04 完成 P2 负责的通知隔离与撤稿部分，P4、P7 的真实生成及部署场景未计入。中断用异常注入模拟，未在物理主机断电。

运行 `make rag-dev` 后，打开[北大夏令营核对](http://127.0.0.1:5173/#/ask?notice=pku-camp-2026)，点“查找答案”。实测显示已结束、截止 2026-06-15 17:00 和已审版本 1。服务仅监听 127.0.0.1 的 5173 和 8765。合成延期与冲突只在回放和截图出现。

### 恢复、回退与下一阶段

发布中断运行 `make sync-live`。需要回退时先停止本地服务，运行 `VITE_RAG_ENABLED=false npm run dev`，保留最新公开数据、已审历史及撤稿清单。不要用旧通知备份覆盖现有公告。操作选项见 [README](../../README.md)。

P2 无阻塞。原计划的离线向量检索与重排已移至五板块改版之后。真实嵌入和重排仍需可用账户、授权与预算，尚未联调。

## 2026-12-29 · P0 和 P1 本地验收

以 `26478bc` 为起点，在当前工作区增量实现，未推送。环境见 [BASELINE.md](BASELINE.md)。本节记录 P2 开发前的 P0、P1 基线。本次没有数据库迁移、线上操作、模型请求或模型费用。

### 已实现

- P0 共用 `scripts/catalog.mjs` 课程目录和 `src/markdown.js` 解析入口。建立独立环境、锁文件、Make 入口、Vite 代理、显式开关、[回归格式](../../eval/regression.schema.json)与[20 项样例](../../eval/fixtures/regression.json)。
- P1 通过 `rag/permissions.json` 控制公开输入，`rag/index.py` 和 `rag/schema.sql` 生成 SQLite FTS5 只读快照。4 门课简介、9 份 Markdown、4 条已审通知，共 17 份记录、34 个检索片段。重复构建不增加记录。
- `rag/retrieval.py` 使用中文双字词和英文、数字关键词进行 BM25 检索，返回可定位的原文。通知使用已审字段及北京时间。`rag/api.py` 提供 healthz、readyz、search、ask。`src/Ask.vue` 通过同源请求展示出处，支持取消、切换范围和返回恢复。原站阅读与通知展示独立运行。
- `src/App.vue`、`src/main.ts` 接入导航、搜索无结果入口、通知核对。`src/Reader.vue` 增加问本篇、引用定位和失效提示。`src/rag/client.ts` 仅在内存暂存最近一次问答。站外私有材料、上传、采集和外部模型不参与检索。

### 验收结果

| 操作 | 结果 |
|---|---|
| `make rag-bootstrap`、`make rag-doctor`、`make rag-build-local` | 退出码 0。FTS5 可用，未开启外发，公开清单无跳过条目。 |
| 原目录与新目录 `cmp`、`npm run build`、开启问答的构建 | 退出码 0。目录逐字节一致，两种构建均通过。 |
| 原采集单测、`make rag-test` | 退出码 0。原 3 项和新增 15 项通过，0 失败、0 跳过。 |
| `make rag-smoke CASE=udp` | 退出码 0。返回 36 − 8 = 28 字节，出处为 `/#/course/network/udp?section=1`。 |
| `make rag-smoke CASE=historic-notice` | 退出码 0。在 2026-12-28 10:00 北京时间回放，4 条均已结束。 |
| `make rag-e2e GROUP=reader` | 退出码 0。桌面 1440、手机 390，实测引用、历史导航、刷新、范围、主题、空结果、取消、停服后原站可用。C04 使用合成 Markdown，仅在测试浏览器替换响应。 |
| `make rag-dev` | 启动前端 5173 和 API 8765，监听回环地址。 |

20 条清单中到期的 C01–C04、T03、U01 已执行并通过。其余 14 项归后续阶段，未计入本轮通过数。本地命令日志在 `work/rag-dev/validation.log`，依赖安装记录在 `work/rag-dev/bootstrap.log`，均不提交。验收中修正了短页落地后目录误选末节及 UDP 首部问题误摘 IPv4 行，并加入回归。

### 演示与回退

运行 `make rag-dev`，打开 [资料问答](http://127.0.0.1:5173/#/ask)。选择第一条 UDP 示例，点编号展开证据、点出处直达“验算长度”。返回后试用“保研通知”，可查看北京大学 2026 年记录的报名截止和核对日期。当前通知是历史样本，问题仅检索本地快照，无法证明其他院校的报名状态。

停止开发进程，关闭 `VITE_RAG_ENABLED` 后用 `npm run dev` 即可回到原站。仅需清理快照时可移除 `work/rag-dev/catalog.sqlite` 及 `work/rag-dev/manifest.json`，再用 `make rag-build-local` 重建。不要删除整个 `work`。原始资料和已发布通知未修改。

### 下一阶段

P0、P1 无待处理阻塞。P2 先建立前后端共享时钟用例，覆盖精确截止、日期级截止、延期和撤稿。进入下一阶段前可运行 `make rag-test` 复核当前基线。实时更新、时效保护、向量检索、生成式回答、OCR 和生产部署未在本期实施。

### 后续记录模板

记录阶段、日期和起点提交，说明已完成与未实现范围、改动文件、迁移及回退。逐项填写命令、环境、退出码、成功失败跳过计数、报告路径、演示预期和实测、外部集成与费用、阻塞项和下一条命令。
