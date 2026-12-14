# 工作台架构与数据设计

研流将工作台和数据库放在本机。Windows 桌面版和浏览器版共用同一套 Vue 页面、FastAPI 接口和 SQLite 数据结构。项目、实验、文献、图表和报告通过本地记录互相关联。产品展示页独立部署，演示使用仓库内的合成数据。

## 运行时结构

```mermaid
flowchart TB
  subgraph Client["工作台入口"]
    Desktop["Tauri 2 与 WebView2"] --> UI["Vue 3 工作台"]
    Browser["本机浏览器或源码预览窗口"] --> UI
    UI --> Renderer["ECharts、PDF.js、Tesseract.js"]
  end
  subgraph Local["本机服务"]
    HTTP["Uvicorn 与 FastAPI"]
    Experiments["实验导入与溯源"]
    Library["项目、文献与批注"]
    Charts["统计、绘图与导出"]
    Research["阅读、检索、笔记与报告"]
    Remote["服务器采样与训练任务"]
    DB[("SQLite 工作区")]
    HTTP --> Experiments --> DB
    HTTP --> Library --> DB
    HTTP --> Charts --> DB
    HTTP --> Research --> DB
    HTTP --> Remote --> DB
    DB --> Snapshots["数据库备份"]
  end
  UI -->|"同源 /api"| HTTP
  Extension["浏览器扩展"] --> Inbox["本机收件箱"]
  Inbox -->|"同步收藏"| Library
  Research -.-> Model["用户配置的模型服务"]
  Library -.-> References["Crossref 与 arXiv"]
  Remote -.-> SSH["已配置的 Linux 服务器"]
  HTTP -.-> Releases["GitHub 正式版信息"]
```

虚线表示按操作发起的连接。基础实验对比、绘图、PDF 浏览、OCR 和本地证据检索可以离线使用。查找书目信息、调用模型、服务器操作和检查更新分别由对应入口触发。

### 三种启动方式

| 入口 | 进程与资源 |
| --- | --- |
| [Windows 安装版](../../apps/desktop/src-tauri/src) | Tauri 启动打包的 Python 子进程。[sidecar.py](../../apps/desktop/sidecar.py) 通过匿名管道向父进程返回本次端口和会话值。窗口关闭后服务随管道关闭而退出 |
| [源码启动器](../../apps/desktop/launch.py) | `launch.py` 使用 pywebview 打开窗口，`--serve` 供本机浏览器和测试使用。`--temporary` 选择临时数据库 |
| [前端开发](../../apps/web/vite.config.ts) | Vite 代理 `/api` 到回环地址的 8765 端口，保留请求 Host。构建时从依赖目录准备 PDF 字体、字符映射、OCR 语言包及本地 Worker |

[本机服务器](../../apps/desktop/local_server.py) 先绑定 `127.0.0.1` 的套接字，再交给 Uvicorn。生产环境中 [FastAPI](../../apps/api/researchflow/main.py) 先注册接口，再挂载工作台静态文件。前端路由使用哈希，`#/experiments` 打开实验中心，`#/plots?saved=1` 定位图表版本 1。

[桌面会话脚本](../../apps/desktop/src-tauri/src/session.js) 为当前窗口同源 `/api/` 的 `fetch` 请求附加会话头。前端通过同源请求获取 PDF、图片和下载内容，再交给阅读器或浏览器处理。源码调试入口使用回环服务和来源检查。

## 代码分工

| 模块 | 负责的工作 |
| --- | --- |
| [apps/site](../../apps/site) | 独立静态展示页、合成曲线、来源示例和 CSV 下载 |
| [apps/web/src](../../apps/web/src) | Vue Router、Pinia、应用导航和页面。`api` 负责 HTTP 访问，`composables` 管理交互状态，`features` 组织阅读器、绘图、助手等业务模块 |
| [实验存储](../../apps/api/researchflow/store.py)与[日志解析](../../apps/api/researchflow/importers) | 将不同日志转换为按轮次索引的观测，保留原始文件和位置，提供来源查询 |
| [workspace](../../apps/api/researchflow/workspace) 与 [library](../../apps/api/researchflow/library) | 项目与分类、关联关系、备份、文献版本、批注、附件、书目交换和重复项合并 |
| [plots](../../apps/api/researchflow/plots) | 数据变换、逐实验取值、分组统计、Matplotlib 出图、工作簿和版本存档 |
| [services](../../apps/api/researchflow/services) | 计划、档案、阅读与翻译、证据索引、模型访问、笔记、成果导出和版本检查 |
| [remote](../../apps/api/researchflow/remote) | AsyncSSH 连接、采样、文件清单、训练任务和选定结果回传 |
| [apps/extension](../../apps/extension) | 采集书目信息，通过 Native Messaging 送入本机收件箱 |

## 从一次测量回到原文件

1. **导入。** `POST /api/runs` 接收文件和实验元数据。服务对导入字节计算 SHA-256，按文件格式解析，在同一事务内写入 `runs` 和 `observations`。远程训练结果复用同一套日志解析和入库函数。
2. **对齐。** 实验中心取两份记录的指标交集和轮次并集。曲线按原始轮次绘制，缺失位置断开。数值 0、该轮缺失某个值、整轮未记录在界面中分别呈现。
3. **定位。** 服务按 `run_id` 和 `epoch` 找到记录，按 `metric` 查找指标。CSV 保留原始表头和物理行，JSONL 保留原文及字段路径，Excel 记录工作表和单元格位置，TensorBoard 保存每个标量的事件序号、事件内序号和字节偏移。
4. **核验。** `GET /api/runs/{run_id}/source` 返回位置、原始表示、解析值及文件摘要。下载原始日志可按字节复算哈希。CSV 长表导出复用相同的字段定位规则。

例如，[合成日志](../../examples/augment/results.csv)的第 74 轮是文件第 75 行。指标 `metrics/mAP50-95(B)` 在第 2 列，原始文本为 `0.7030`，计算所用的数值为 `0.703`。保留两种表示可同时支持统计和逐字核对。

### 图表处理与版本

[实验中心](../../apps/web/src/composables/useWorkspace.ts)用 ECharts 交互查看一至两份日志。[科研绘图](../../apps/api/researchflow/plots/statistics.py)一次处理最多八份，先逐实验执行可选归一化和滑动平均，再按轮次或取值规则汇总。缺失和轮次中断会重启平滑窗口。分组时只统计有效样本，样本标准差至少需要两个观测。

预览和导出复用同一份绘图参数与计算逻辑。点击预览时，前端按图轴坐标定位系列或轮次，再取回该实验处理前后的数值，最后进入来源查询。保存图表时写入当版设置、各实验的元数据与文件哈希、PNG 图像。打开旧版本时按实验 ID 和哈希核对来源。原实验移除后仍可查看旧图和来源摘要。

### 文献阅读与证据

PDF 版本按文件哈希去重，阅读器按版本加载文件和批注。服务先从已缓存的页文本读取内容，未命中时用 pypdf 提取。扫描页可在前端使用本地 OCR，将识别结果按版本哈希和页码写回。译文缓存同时区分 PDF、页码、语言和翻译指纹。指纹包括模型地址、模型名、术语表及原文，便于在输入变化后重新翻译。

[证据检索](../../apps/api/researchflow/services/evidence.py)从指定材料中收集文献页、批注、笔记、报告和实验指标摘要。每次查询在内存中构造 SQLite FTS5 候选索引，结合词频向量的余弦相似度排序。当前 PDF 版本的已保存译文可帮助找到对应原文。原始文字经 OCR 修正后，与新原文不匹配的旧译文退出检索。

[段落定位](../../apps/api/researchflow/services/paper_evidence.py)只对入选片段解析版面。成功定位的引用保存版本、页码、段号及规范化原文的 SHA-256。整页译文无法逐段对应时保留页级链接。科研助手默认在本机组织材料，开启生成时才将问题和编号证据提交给配置的模型。文献页面命中的译文只参与本地匹配，提交的是对应原文。回答与当次证据一并保存。

### 外部数据与任务生命周期

- **浏览器收藏。** 扩展发送元数据，本机接收程序写入 `inbox`。用户同步时逐项写入文献库，处理成功后移除对应收件文件，失败项保留供重试。
- **翻译任务。** [进程内队列](../../apps/api/researchflow/services/jobs.py)运行最多三个工作线程，提供状态查询与 SSE 进度。重启服务后任务状态清空，已完成的逐页译文仍在数据库中。
- **服务器。** 连接使用本机 SSH Agent 和已登记的主机指纹。只读采样与训练提交分开。任务提交前按文件哈希、忽略规则及已有清单预览变化，提交、停止与重试需要确认。任务状态和事件写入 SQLite，可在重新打开工作台后刷新。
- **模型配置。** SQLite 保存模型地址、名称、术语表和凭据标识，密钥由系统凭据库保存。连接测试、翻译与生成使用配置的模型服务。
- **版本检查。** 设置页先读取应用版本。用户发起检查时，本机服务查询 GitHub 正式版信息。可选签名更新入口见[桌面构建](desktop.md)。

## SQLite 数据设计

核心记录按整数 ID 定位，远程训练使用字符串任务 ID。下图展示主要外键关系，关联表和按哈希查找的缓存见下表。

```mermaid
erDiagram
  runs ||--|{ observations : records
  runs ||--o| run_meta : describes
  projects ||--o{ project_runs : groups
  runs ||--o{ project_runs : joins
  projects ||--o{ paper_projects : groups
  papers ||--o{ paper_projects : joins
  papers ||--o{ paper_versions : versions
  papers ||--o{ paper_pdf_links : links
  papers ||--o{ attachments : attaches
  papers ||--o{ annotations : owns
  paper_versions |o--o{ annotations : anchors
  annotations ||--o{ annotation_tags : labels
  documents ||--o{ document_versions : revisions
  projects ||--o{ project_plots : groups
  projects ||--o{ project_jobs : groups
  servers ||--o{ server_samples : samples
  servers ||--o{ external_watches : observes
  external_watches ||--o{ external_samples : samples
  servers |o--o{ training_jobs : executes
  training_jobs ||--o{ training_events : records
  training_jobs ||--o{ remote_results : produces
  runs ||--o| remote_results : imports
```

| 数据表 | 主键、关联与保留规则 |
| --- | --- |
| `runs`、`observations`、`run_meta` | `runs.content` 是源文件 BLOB。观测以 `(run_id, epoch)` 为联合主键，`readings` 的顺序与 `runs.metrics` 一致。删除实验会级联删除观测和扩展档案 |
| `projects`、`papers`、`folders`、`tags` | 项目和文献以 `deleted_at` 标记回收站，项目归档另用 `archived`。文件夹通过 `parent_id` 建树，删除父文件夹后子项的父级置空 |
| `project_runs`、`project_tags`、`paper_projects`、`paper_folders`、`paper_tags`、`paper_runs` | 每张关联表以两端 ID 为联合主键，在另一端建立反查索引。解除关联保留两端记录 |
| `paper_versions`、`attachments`、`annotations` | PDF 的 `sha256` 全库唯一，附件按 `(paper_id, sha256)` 去重。文献指向当前版本，批注保留原版本、页码、引用文本和选区矩形 |
| `smart_collections`、`paper_merges` | 智能收藏夹保存查询条件。合并记录保存两端 ID 和快照，支持从回收站撤销合并 |
| `paper_text`、`translations` | 页文本按 `(sha, page)` 索引，译文按 `(sha, page, fingerprint, language)` 索引。`sha` 来自具体 PDF 版本 |
| `plans`、`preferences`、`glossaries`、`model_config` | 分别保存任务、界面偏好、项目术语和模型配置。删除项目后计划任务仍保留，项目 ID 置空 |
| `paper_pdf_links`、`reading_positions` | 原文链接与已导入 PDF 分开保存。阅读进度按文件版本恢复 |
| `annotation_tags`、`annotation_origins` | 批注通过标签跨论文检索，跨版本复制保留原文件版本、页码和选区坐标 |
| `documents`、`document_versions`、`figures` | 文档保存文献、实验、标签与证据。每次有内容变化的保存都写入一份带 SHA-256 的快照。插图按内容哈希去重 |
| `analyses`、`analysis_details` | 保存当次问答的证据、所属项目和计算过程。检索时临时创建内存 FTS5 索引，请求结束后释放 |
| `project_jobs`、`project_plots`、`plot_styles` | 项目关联训练任务与图表版本，绘图样式独立保存供复用 |
| `saved_plots` | `id` 标识独立版本，`(name, version)` 唯一。`config`、`sources` 是 JSON，`image` 为 PNG 字节，与当前实验列表分开保存 |
| `servers`、`server_samples` | 保存连接描述和每台服务器最近 240 条显式采样。删除服务器配置时同步移除其样本 |
| `training_jobs`、`training_events`、`training_context`、`remote_results` | 保存任务参数、代码快照、状态变化与结果相对路径。用 `run_id` 连接训练任务和实验 |
| `external_watches`、`external_samples` | 保存用户指定的外部进程身份与只读采样。与研流提交的训练任务分别管理 |

## 迁移与恢复

SQLite 默认位于 Windows 用户本地应用数据目录下的 `ResearchFlow` 文件夹。`RESEARCHFLOW_DB` 可指定另一个数据库文件的绝对路径。工作台按浏览器来源缓存最近查看的实验、指标、轮次和绘图模板，主题及侧栏偏好还会写入数据库。

[迁移入口](../../apps/api/researchflow/migrations/__init__.py)打开数据库时读取 `PRAGMA user_version`。升级已有库前先生成快照，在显式事务中执行增量迁移，通过检查后更新版本号。

| 数据库版本 | 变化 |
| --- | --- |
| 1–3 | 建立实验库、项目与文献管理，增加文献收藏标记 |
| 4 | 加入绘图、研究服务、服务器和智能收藏夹 |
| 5 | 保存文档版本、分析详情、绘图样式和远程实验来源，清理旧的检索临时表 |
| 6 | 建立跨资源项目关联、阅读位置、批注标签与原始出处、外部进程采样 |
| 7 | 单独保存浏览器采集时选择保留的原文链接 |
| 8 | 记录已合并和已移除的标签 ID。恢复旧版笔记或报告时按 ID 映射到现存标签，原始历史快照保留不变 |

[备份校验](../../apps/api/researchflow/migrations/snapshots.py)检查 SQLite 完整性、外键、实验行数，以及实验文件、PDF 和附件的 SHA-256。手动备份、升级备份和恢复前快照按数据库文件名分目录保存。恢复时先校验待恢复副本，按需升级，再备份当前库并写回。数据库快照覆盖库内表与文件，系统凭据、收件箱和浏览器缓存各自管理。

进一步阅读可参见[接口契约](api.md)、[开发与验收](development.md)、[文献管理](../library.md)、[浏览器扩展](../browser.md)和[服务器操作](../servers.md)。
