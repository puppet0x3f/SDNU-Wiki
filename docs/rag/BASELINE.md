# P0 原站基线

2026-12-29（北京时间），当前工作区 `main` 的起点为 `26478bc5853ceadfdd3e8dbc42eab7c18dd80981`，与 Level 3 方案一致。开始时 `src/library.ts` 和 `src/style.css` 有尚未提交的 ICP 默认值与页脚居中样式，均保留。仓库中没有单独的 AGENTS.md、CI 配置、RAG 模块或 Makefile。

- 用 Node 24.14.1、npm 11.11.0 和原 `package-lock.json` 执行 `npm ci`、`npm run build`，原站类型检查及构建通过。原 `.venv` 中的 Python 3.14.3 执行 `python -m unittest discover -s tests -v`，3 项通过。测试中的超时来自受控模拟。
- 构建前从原 `vite.config.ts` 导出 `__COURSES__`，与新 `node scripts/catalog.mjs` 逐字节比较一致。4 门课共 9 份 Markdown，保留原顺序、ID、类型、路径、扩展名、字节数。后续测试还会对照实际文件。新增 Playwright 只用于开发测试。
- 原站使用 Vue Hash 路由，`Reader.vue` 异步渲染 Markdown 后按 h2、h3 的实际顺序建立目录。`?section=1` 表示第二个标题。普通搜索、课程筛选、收藏、阅读主题和通知详情保留原入口。
- `scripts/feed.py` 仍由人工审核后发布，3 个栏目有 4 条公开历史通知。检索只读公开数据和已许可课程。核对时间与栏目扫描时间分开，未读取私有待审内容，未触发网页抓取。
- 本轮在本机建立独立的 `.venv-rag`。原站部署约定将公开数据和资料同前端构建产物分开维护。没有访问生产服务器，ECS 当前配置、生产资料量和线上负载未知。
