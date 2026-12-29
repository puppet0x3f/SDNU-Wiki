# SDNU Wiki 山师学习指南

面向山东师范大学同学的非官方学习指南。P3 本地版将学科竞赛、保研招生、导师实习、课程资料和 CCF 会议放入同一套搜索与收藏。首页可按截止时间排序，点日历上的日期查看当日事项。课程学期仅供自学参考。点击「开始阅读」进入课程资料库。按 Cmd/Ctrl + K 搜索全站，在课程阅读页内使用该快捷键可搜索课程与资料。

[手机端预览](docs/mobile.png)　[课程目录](courses/)　[保研来源](scripts/sources.json)　[竞赛、导师与会议来源](scripts/channels.json)

![SDNU Wiki 首页](docs/home.png)

## 本地运行

使用 Node.js 22.12+ 或 24，首版在 Node.js 24 上测试。前端自带已核对的初始内容，离线也可浏览。开启本地资料问答请用下文的 `make rag-dev`。

```sh
npm ci
npm run dev
```

`npm run build` 执行类型检查并生成 `dist/`，用 `npm run preview` 本地预览。页面使用哈希路由，详情链接可直接刷新。收藏只保存在浏览器。反馈默认使用仓库 Issues，公开留言请勿填写个人敏感信息。可参照 `.env.example` 在 `.env.local` 设置公开联系邮箱、实际 ICP 备案号后重新构建。

## 资料阅读

进入「课程资料」查看资料总览。左栏按课程展开，正文右侧根据 Markdown 二、三级标题生成本页目录。手机上通过「资料目录」与「本页目录」切换。按 Cmd/Ctrl + K 搜索课程、别名或资料标题。可复制单篇链接，例如 `/#/course/network/udp`。阅读主题支持跟随系统、浅色和深色。

## 课程维护

每个 `courses/*.md` 首行是单行 JSON，后面是课程简介。复制一门课，修改唯一 id、名称、搜索别名、建议学期、专业、更新日期和排序。files 中每项依次为类型、标题和文件名，文件放入 `public/files/`。Markdown 文件可省略 .md 后缀，首行标题取自目录。PDF 由浏览器内置阅读器打开，Word、PPT 和 ZIP 提供下载。例子为 `["讲义","网络分层","layers.pdf"]`。保存后重启 Vite 或重新构建。仅收录已获公开许可、已去除个人信息的内容。撤下资料时同时移除服务器原文件和目录项，重新构建后检查旧链接。

## 统一采集、核对与发布（P3）

从项目根目录运行，使用 Python 3.10+ 和已安装前端依赖的 Node.js。先在独立目录试采。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
make feed-preview
.venv/bin/python scripts/feed.py pending --work work/feed-preview/private
```

- `make feed-preview` 首次把公开数据复制到 `work/feed-preview/data`，试采的快照和待审队列保存在 `work/feed-preview/private`。重复运行比较前一次快照。该目录独立于正常的发布流程。
- `make feed-scan` 使用项目的 `work/` 和 `public/data/`。两条命令都可加 `SECTION=competitions` 单独运行一个板块。其他值为 `notices`、`labs`、`conferences`、`courses` 和默认的 `all`。全量执行会先用前端共用的 `scripts/catalog.mjs` 校验已授权的本地课程和文件，再扫描 10 个外部来源。课程资料只读本地目录。
- 采集器对有 `links` 的来源检查当前列表，按标题规则选择同站详情，并持续复查已收录的链接。没有 `links` 时直接跟踪指定主页或征稿页。首次建立快照时会包含历史条目。标题或正文发生变化后，原文与差异仅写入私有目录。检查状态写入 `sources.json`。来源超时保留已审内容，附件内部的变更仍需人工确认。

### 在项目目录核对与发布

1. 用 `.venv/bin/python scripts/feed.py pending` 查看分板块的网址清单。核对 `work/pending.json` 的 text、diff、官网和附件。把确认收录的完整记录组成 JSON 数组写入 `work/reviewed.json`。原文和未审数据不要放入公开目录。
2. 保研记录沿用 [notices.json](public/data/notices.json) 的格式。posted 和 checked 填发布日期与核对日期。start、end、materials 为报名开始、报名截止、材料截止，按北京时间写成 `YYYY-MM-DD` 或 `YYYY-MM-DDTHH:mm`，未知留空。已结束且无明确截止日期时用 `"closed": true`。延期更新 end、change 和补充公告链接 supplement。
3. 竞赛、导师、会议参考 [opportunities.json](public/data/opportunities.json)。section 和 source_key 与来源配置一致，url 为原文。dates 中各节点分别填写 label、at 和 zone。国内日期可只填年月日，海外时刻保留原始时分和 AoE 或 UTC，网页另行换算北京时间。只有原文明示长期招收时才设置 `"ongoing": true`。
4. 运行 `.venv/bin/python scripts/feed.py publish`。整批通过校验后按官网网址合并，仅写入允许公开的字段。同网址保持原 id，旧版保存在 `work/previous.json` 或 `work/previous-opportunities.json`。发布后核对详情页、原文和剩余待审项。新增保研通知获准参与问答时，把 `notice:<id>` 加入 `rag/permissions.json` 的 `ids`。本期跨板块搜索直接读取已审数据，资料问答仍只覆盖课程和获准的保研通知。

### 延期、撤稿和恢复

- 旧记录可以原样使用。人工确认后可加 `event_year`（活动年）、`cohort_year`（毕业届别），均为四位整数。发布日期的年份单独筛选。可选的 `checked_at` 用北京时间 `YYYY-MM-DDTHH:mm`，`source_key` 填 `scripts/sources.json` 中对应的栏目 URL。`evidence_excerpt` 只能放允许公开的核实摘录，有附件疑点时用 `attachment_pending: true`。
- 同一活动改用新网址时，给两条记录填写相同的 `event_id`。若时间不同，问答会并列展示两个来源。核实替代关系后，在新记录的 `supersedes` 填旧通知 id。未确认的延期只提示待复核，保留上一次已审日期。
- 栏目最近成功检查应在 36 小时内，人工核对应在 7 天内，临近截止 48 小时内收紧到 24 小时。只有核对日期时按当天零时计算。截止精确到分钟时到点结束，只有截止日期时当天提示查看原文。报名与材料分别判断。
- 确认撤稿后运行 `.venv/bin/python scripts/feed.py withdraw --id <记录ID>`，适用于四类外部信息。这会登记撤稿、移除公开记录并使旧索引中的同一条通知失效。随后运行 `make rag-build-local` 更新本地搜索包。撤稿、扫描与发布必须使用同一组 `--public` 和 `--work`，默认状态目录为工作目录下的 `rag-dev`，可用 `--rag-root` 指定。
- 扫描和发布自动同步。中断后运行 `make sync-live` 继续未完成的更新。自定义路径可用 `.venv-rag/bin/python -m rag.cli sync-live --public /srv/sdnu/data --root /opt/sdnuwiki/work/rag-dev`。访问被暂停时请先检查撤稿和风险记录，损坏时从可信备份恢复。不要删除 `state.sqlite` 或 `live/`，也不要用旧版覆盖最新通知。
- 历史回放仅限本地命令，例如 `.venv-rag/bin/python -m rag.cli history --as-of 2026-06-09T10:00:00+08:00`。首次同步前的情况无法还原。当前撤稿与授权限制对历史回放同样生效。

## 宝塔与 Nginx

备案及服务范围确认后再开放公网。将构建产物放在站点根目录，源码、Python 环境与 work 必须在站外。建议将 data 和 files 从首次构建产物单独复制到 `/srv/sdnu/`，在站点 Nginx 配置中加入以下两段。

```nginx
location ^~ /data/ {
    alias /srv/sdnu/data/;
    add_header Cache-Control "no-store";
    autoindex off;
}
location ^~ /files/ {
    alias /srv/sdnu/files/;
    autoindex off;
}
```

首次使用 P3 前端时，公开数据目录还需包含已审的 `opportunities.json` 和相应来源状态。后续更新前端只替换 `index.html`、`assets/` 和 `guide.svg`。单独同步新增和撤下的资料，不用本地种子数据覆盖已发布通知。建议保留上一版前端与异地资料备份。需要更正通知时，核实后按正常发布流程提交一条新修订。

假设源码和虚拟环境位于 `/opt/sdnuwiki`，公开目录已按上文初始化。在宝塔计划任务中设定北京时间每天 08:00、20:00，以具有相应读写权限的账户执行第一条命令。人工核对后手动执行第二条。采集脚本返回非零时查看日志并补查受影响来源。

```sh
/opt/sdnuwiki/.venv/bin/python /opt/sdnuwiki/scripts/feed.py scan --public /srv/sdnu/data
/opt/sdnuwiki/.venv/bin/python /opt/sdnuwiki/scripts/feed.py publish --public /srv/sdnu/data
```

## 本地资料问答（P0–P2）

从仓库根目录运行。沿用上面的 Node 环境，另需 Python 3.11+（带 SQLite FTS5）、Make 和本机 Chrome 或 Playwright Chromium。原采集虚拟环境 `.venv` 保持独立。首次装依赖需要访问 npm 和 Python 软件源。下面的检索、运行与测试不需要模型密钥、GPU 或联网抓取。

```sh
make rag-bootstrap
make rag-dev
```

打开 [问资料](http://127.0.0.1:5173/#/ask)，点击 UDP 示例，点击编号查看原文片段，再点下方出处定位到“验算长度”。进课程正文点“问本篇”可只查当前文件。保研通知详情的“核对截止时间”限定为这一条通知。在终端按 Ctrl+C 同时停止两个本地服务。

| 命令 | 行为和产物 |
|---|---|
| `make rag-bootstrap` | 用 `requirements-rag.lock` 安装 `.venv-rag`，按 `package-lock.json` 重建前端依赖。可用 `PYTHON=python3.12` 选择解释器。 |
| `make rag-doctor` | 只读检查 Node、Python、FTS5、依赖、公开目录和本地模式。不会输出密钥。 |
| `make rag-test` | 在临时目录运行索引、接口和本期回归断言。原采集测试另用 `.venv/bin/python -m unittest discover -s tests -v`。 |
| `make rag-build-local` | 校验目录并重建 `work/rag-dev/catalog.sqlite` 和 `manifest.json`。新增未授权条目列在 `skipped`。 |
| `make sync-live` | 只同步已审通知和发布状态，不重建课程索引。重复执行不会重复写入相同版本。 |
| `make rag-test GROUP=notices` | 运行前后端共用时钟样例及 P1、P2 累积测试。 |
| `make rag-replay CASE=extension` | 临时站点模拟发现延期、人工复核、发布。换成 `withdraw` 验证回滚后撤稿，`publish-interrupted` 验证发布中断恢复。 |
| `make rag-e2e GROUP=portal` | 浏览器实测五个板块、搜索与收藏、日期筛选和会议时区换算，覆盖 1440 和 390 像素宽度。 |
| `make rag-e2e GROUP=notices` | 在临时站点验证延期、冲突、替代和撤稿，桌面与手机截图写入 `work/rag-dev/p2/`。 |
| `make rag-smoke CASE=udp` | 在已构建的快照上核对 28 字节和小节链接。 |
| `make rag-smoke CASE=historic-notice` | 用北京时间 2026-12-28 10:00 验证原有 4 条历史通知均已结束。 |
| `make rag-e2e GROUP=reader` | 独立临时索引和随机回环端口，实测桌面、手机、原文返回和停服降级，结束后自动清理。没有 Chrome 时先运行 `npx playwright install chromium`。 |
| `make rag-dev` | 自动构建本地索引，启动前端 5173 和后端 8765，仅监听 127.0.0.1。端口占用可指定 `RAG_WEB_PORT` 和 `RAG_API_PORT`。 |

一次性命令成功返回 0，失败返回非零并打印原因。开发服务保持前台运行。`npm run dev` 和 `npm run build` 默认隐藏问答，`make rag-dev` 会开启 `VITE_RAG_ENABLED=true`。单独构建问答版可用 `VITE_RAG_ENABLED=true npm run build`，静态文件本身不含检索服务。

`node scripts/catalog.mjs` 可将和 Vite 完全一致的课程清单输出到标准输出。只收录 `rag/permissions.json` 允许的课程简介、公开 Markdown 和 `public/data/notices.json` 已发布字段。课程原文变化后重新构建索引。通知查询以当前已审版本、风险标志和撤稿清单为准，无需等待重建。开发快照与版本记录放在站点外，不上传到公开目录。问答按关键词摘录原文、按字段核对时间，可能找到相关段落却没有直接答案。

同源接口前缀为 `/api/rag/v1`。`GET /healthz` 检查进程，`GET /readyz` 检查索引，`POST /search` 返回证据，`POST /ask` 返回附证据编号的摘录或字段。`question` 限 1–500 字，`scope.domain` 取 `auto`、`course` 或 `notice`。可选的 `course_id`、`file_id` 和 `notice_id` 用于限定范围。`/search` 额外接受 `limit`（1–10）。例如在本地运行期间执行以下命令。

```sh
curl -sS http://127.0.0.1:5173/api/rag/v1/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"UDP 长度为 36 字节时，应用数据有多长？","scope":{"domain":"course","course_id":"network","file_id":"udp"}}'
```

参见[原站基线](docs/rag/BASELINE.md)、[本地验证与回退记录](docs/rag/PROGRESS.md)和[20 项回归清单](eval/fixtures/regression.json)。
