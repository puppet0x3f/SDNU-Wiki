# SDNU Wiki 山师学习指南

面向山东师范大学同学的非官方学习资料与保研通知索引。首版收录 4 门计算机相关课程、9 份原创 Markdown 资料和 3 个学院官网的 4 条历史通知。课程学期仅供自学参考。首页插画由 AI 生成，灵感来自长清湖校区图书馆。

[手机端预览](docs/mobile.png)　[课程目录](courses/)　[通知来源](scripts/sources.json)

![SDNU Wiki 首页](docs/home.png)

## 本地运行

使用 Node.js 22.12+ 或 24，首版在 Node.js 24 上测试。前端自带可用的初始资料和通知，不运行采集脚本也能阅读。

```sh
npm ci
npm run dev
```

`npm run build` 执行类型检查并生成 `dist/`，用 `npm run preview` 本地预览。页面使用哈希路由，详情链接可直接刷新。收藏只保存在浏览器。反馈默认使用仓库 Issues，公开留言请勿填写个人敏感信息。可参照 `.env.example` 在 `.env.local` 设置公开联系邮箱、实际 ICP 备案号后重新构建。

## 资料阅读

进入「课程资料」查看资料总览。左栏按课程展开，正文右侧根据 Markdown 二、三级标题生成本页目录。手机上通过「资料目录」与「本页目录」切换。按 Cmd/Ctrl + K 搜索课程、别名或资料标题。可复制单篇链接，例如 `/#/course/network/udp`。阅读主题支持跟随系统、浅色和深色。

## 课程维护

每个 `courses/*.md` 首行是单行 JSON，后面是课程简介。复制一门课，修改唯一 id、名称、搜索别名、建议学期、专业、更新日期和排序。files 中每项依次为类型、标题和文件名，文件放入 `public/files/`。Markdown 文件可省略 .md 后缀，首行标题取自目录。PDF 由浏览器内置阅读器打开，Word、PPT 和 ZIP 提供下载。例子为 `["讲义","网络分层","layers.pdf"]`。保存后重启 Vite 或重新构建。仅收录已获公开许可、已去除个人信息的内容。撤下资料时同时移除服务器原文件和目录项，重新构建后检查旧链接。

## 采集、核对与发布

Python 3.10+。以下命令从项目根目录运行。默认使用本地 `public/data` 验证，生产环境需指定独立的公开数据目录。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/feed.py scan
```

1. `scan` 低频读取 [山东大学](https://www.cs.sdu.edu.cn/yjsjy.htm)、[北京大学](https://cs.pku.edu.cn/zsxx/yjszs.htm)、[中国科学技术大学](https://cs.ustc.edu.cn/yzdt/list.htm) 三个栏目的当前列表页。首次采集建立正文快照，可能包含历史条目。按原文网址去重，正文或标题变更写入 `work/pending.json`，来源检查状态写到 `sources.json`。超时不删除已发布通知。采集不覆盖附件内部变化，临近截止请以官网为准。
2. 私下阅读待审条目的 text 和 diff，核对官网及附件。将确认要新增或更新的完整记录组成 JSON 数组写入 `work/reviewed.json`，可复制 `public/data/notices.json` 的一项作为模板。不要把原文和待审内容提交到仓库。
3. id 用于分享链接，url 使用原公告地址。posted 和 checked 填发布日期与核对日期。start、end、materials 分别为报名开始、报名截止、材料截止，按北京时间写成 `YYYY-MM-DD` 或 `YYYY-MM-DDTHH:mm`。未知留空。已结束且无明确截止日期时设置 `"closed": true`。延期更新原记录的 end，并填写 change 和补充公告链接 supplement。
4. 运行 `.venv/bin/python scripts/feed.py publish`。同网址替换原记录，保留原 id。发布先校验日期再整体替换，旧版在 `work/previous.json`。本地开发刷新即可查看，生产目录见下节。发布后复核详情页、剩余待审条目和官方链接。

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

后续更新前端只替换 index.html、assets、mark.svg、campus.webp。单独同步新增和撤下的资料，不用本地种子数据覆盖已发布通知。建议保留上一版前端与异地资料备份。回滚通知时将工作目录的 previous.json 复制为公开数据目录中的 notices.json。

假设源码和虚拟环境位于 `/opt/sdnuwiki`，公开目录已按上文初始化。在宝塔计划任务中设定北京时间每天 08:00、20:00，以具有相应读写权限的账户执行第一条命令。人工核对后手动执行第二条。采集脚本返回非零时查看日志并补查受影响来源。

```sh
/opt/sdnuwiki/.venv/bin/python /opt/sdnuwiki/scripts/feed.py scan --public /srv/sdnu/data
/opt/sdnuwiki/.venv/bin/python /opt/sdnuwiki/scripts/feed.py publish --public /srv/sdnu/data
```
