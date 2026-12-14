# 课知 · 基于 SeekDB 的课程管理与 RAG 学习助手

面向数据库系统综合应用实验题目二。教师管理课程与公共资料，学生选退课、管理个人笔记，用本课程的授权片段提问。React + TypeScript + Vite，FastAPI + PyMySQL，SeekDB 同库存储关系和向量。默认本地 Ollama，使用预先下载的模型，演示无需付费密钥。

**先打开 [从零开始验收](docs/从零开始验收.html)**。解压完整文件夹后用浏览器打开 HTML，含操作脚本、可展开的追问、源码入口、ER 图和 6 张实机截图。若 Markdown 阅读器不能直接打开 HTML，请用资源管理器双击。

## 这台已配置好的电脑

1. 在项目根目录双击“启动课知.cmd”。已在运行则直接访问 [课知](http://127.0.0.1:5173/)。服务只监听本机，保留启动窗口。
2. 账号 student1、student2、student3、teacher1、teacher2。初始密码均为 `LearnDemo2026!`，仅限本机演示。进入“数据库原理”试问“为什么转账不能只扣钱，不加钱？程序中途出错怎么办？”。
3. 双击“查看数据库.cmd”查看实时的普通查询、多表 JOIN、统计、证据及 EXPLAIN。切换账号要先退出，操作后重开 SQL 窗口查看最新状态。
4. 在启动窗口按 Ctrl+C 停止 Web 与 worker。Docker 数据卷持久保留。需要停止演示库时从项目根目录运行 `docker compose stop seekdb`，不删除卷。演示账号登录令牌有效期一小时。

## 换电脑安装

Windows 版需要 Docker Desktop（Linux 容器）、Python 3.12 或 3.13、Node.js 22 或 24、Ollama。已在 Python 3.12、Node 24、SeekDB 1.4 镜像上运行。首次安装要联网下载依赖与模型。打开 Docker Desktop、Ollama，在解压后的项目根目录打开 PowerShell。先确认 `python --version`。

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock.txt
.\.venv\Scripts\python.exe scripts/setup_env.py
npm.cmd --prefix frontend ci
ollama pull qwen3-embedding:0.6b
ollama pull qwen3:4b
docker compose up -d seekdb
~~~

双击“启动课知.cmd”，等到“课知已就绪”，然后在它的黑窗口按 Ctrl+C 暂停应用，保留数据库。在根目录 PowerShell 中执行一次：

~~~powershell
Push-Location backend
..\.venv\Scripts\python.exe -m app.demo
Pop-Location
~~~

此命令给预置的数据库原理课补充 student2 选课及 6 份自编资料，完成解析和向量化。再次启动应用即可演示。重复初始化保留已有密码、业务数据及手动删除状态。如果只做空系统演示，bootstrap 自带五个账号和三门课，可自行上传资料。

- 数据库端口 2881、后端 8000、前端 5173、Ollama 11434。课程页面可上传文本型 PDF、UTF-8 TXT 和 Markdown。10 MiB / 文件，默认 32 段 / 文件，每段最多 600 字符。原文件在 storage/uploads，逻辑删除撤销业务访问，未物理擦除。
- 脚本按顺序启动 SeekDB、初始化 SQL、Uvicorn、解析和本地索引 worker、Vite。启动时检查模型是否存在，健康页只检查数据库和 API，不代表模型一定可用。题目和资料都不自动发送到云端。
- `.env` 内含本机数据库密码及 JWT 密钥，首次由 setup_env.py 随机生成。不要覆盖已绑定数据卷的配置，不要分享 .env、数据库卷、上传目录、个人文件或模型缓存。代码包的演示数据由脚本重新生成。

## 验证

数据库已启动时从项目根目录运行。使用独立的 course_assistant_test，避免演示 worker 抢走 pytest 临时任务。再次打开普通 PowerShell 即回到默认配置。

~~~powershell
npm.cmd --prefix frontend run build
Push-Location backend
$env:DB_NAME='course_assistant_test'
..\.venv\Scripts\python.exe -m app.bootstrap
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe -m app.demo
..\.venv\Scripts\python.exe -m app.check_demo
Remove-Item Env:DB_NAME
Pop-Location
~~~

pytest 使用真实数据库与可控的模型替身，不产生推理费用。check_demo 使用本地真实模型，要求预置示例资料及选课状态未被更改，生成的措辞和耗时可能波动。不要在演示中的同一库并行跑测试。单独查看演示库可在 backend 下使用 `..\.venv\Scripts\python.exe -m app.show_sql`。

## 可选云端方案

保留百炼向量化与 DeepSeek 生成。仅在允许发送问题和资料片段且确认费用后启用。本机验收采用 local，未实测云端整链。若换到 cloud，建议单独设置新的 DB_NAME 并上传独立演示资料。不同向量空间按 profile 隔离，同为 1024 维也不能混搜。不要改卷密码。原有云端项目升级后要显式设置 MODEL_MODE=cloud。

1. 在本地 .env 配置 MODEL_MODE=cloud、DASHSCOPE_API_KEY、DASHSCOPE_WORKSPACE_ID、DEEPSEEK_API_KEY 和 DEEPSEEK_MODEL。示例模型名 deepseek-flash，可依账号可用模型调整。配置可参考 [百炼配置](docs/embedding-setup.md) 及 [DeepSeek 文档](https://api-docs.deepseek.com/zh-cn/)。
2. 重启应用，后台只解析，不自动将历史资料传到付费接口。打开课程上传演示文件，右键复制资料下载链接，documents 和 download 之间的数字就是资料 ID。切换到 backend 目录执行下一步。手动向量化时仅对明确授权的文件运行下面命令，示例 123 替换成真实文件编号。
3. `..\.venv\Scripts\python.exe -m app.workers.vectors --live --document-id 123`。页面刷新出现“可检索”后，提问将实际调用云端模型。文件替换或重试要重新处理对应版本。服务不会在本机与云端之间自动切换。

## 资料入口

- [数据库设计与完整 ER](docs/database.md) · [建表](sql/001_schema.sql) · [演示账号与课程](sql/002_seed.sql) · [查询](sql/004_queries.sql)。bootstrap 还会应用 003、005、006、007，处理向量列、任务元数据、检索请求。002 的密码占位符由程序替换，请勿当独立 SQL 全文直接粘贴。
- [现场验证](docs/verification/现场验证.md) · [教程实验记录](docs/教程实验记录.md) · [原始验收计划](docs/acceptance.md) · [任务书文本](docs/experiment-requirements.txt)。
- 原项目基线为 Grant-ccc/kezhi 的 6fdec85。早期里程碑及产品规划只代表当时状态。此包供验收、复现与组内练习，课程最终报告和评优录屏需另行按要求准备。
