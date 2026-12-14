# 研流本地接口

这份契约对应 ResearchFlow 0.4.0。参数类型与必填项可从当前服务的 `GET /openapi.json` 查看，也可以直接调用 [FastAPI 应用](../../apps/api/researchflow/main.py) 的 `app.openapi()`。手工验收可从[实验示例](../guides/experiments.md)或[科研绘图](../guides/plotting.md)开始。

## 请求约定

工作台使用同源相对路径。默认交换 JSON，标为「表单」的上传使用 `multipart/form-data`。路径中的 `{key}` 表示当前资源的整数 ID，`{job_id}` 为任务字符串 ID。查询参数通过 `URLSearchParams` 编码，数组查询重复同名参数。

Tauri 窗口会给同源 `/api/` 的 `fetch` 请求附加 `X-ResearchFlow-Session`。下载文件、展示图片和读取事件流也走 `fetch`。浏览器调试入口直接连接本机服务。详细启动方式见[桌面构建与验收](desktop.md)。

成功查询通常返回 200，新增记录通常返回 201，删除成功返回 204 且无正文。失败响应的 `detail` 为说明文字或 FastAPI 参数错误列表。常见状态包括 403 会话或来源不匹配、404 记录不存在、409 当前状态冲突、413 文件过大、422 参数或数据无效。

## 临时示例工作区

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| POST | `/api/example` | 提交随应用发布的两份 CSV 字符串 `augment, baseline`，按 SHA-256 核对后创建独立的临时工作库，返回 `id` |
| GET, DELETE | `/api/example` | 用当前示例的请求头获取项目、原文位置、实验、分析与报告的链接，或关闭该示例 |

在进入示例后，每个 API 请求都附带 `X-ResearchFlow-Example`，值为示例的 `id`。示例独立保存中英文文本与合成训练记录，允许修改和导出。示例关闭后，使用旧标识访问会返回 410。正常个人工作区不发送此请求头。桌面端仍需本机服务的会话校验。

## 实验与精确溯源

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| GET | `/api/health` | 返回 `{"status":"ok"}` |
| GET, POST | `/api/runs` | 查询返回 `Run[]`，新记录在前。表单提交 `file` 和非空 `name`，可选 `dataset`、`seed`、`evaluation`。导入成功返回 201 和 `Run` |
| GET, DELETE | `/api/runs/{run_id}` | 读取 `Detail`，记录按 epoch 升序。删除会移除快照和指标，界面先请求确认 |
| GET | `/api/runs/{run_id}/source` | 查询 `epoch`、`metric`，返回 `Source`。不存在的实验、轮次或指标返回 404 |
| GET | `/api/runs/{run_id}/original` | 下载导入时的原始文件字节，文件名来自 `Content-Disposition` |
| GET | `/api/export.csv` | 查询 `metric`，传入一或两个不同的 `run_id`。返回带 UTF-8 BOM 的单指标长表。按耗时对齐可同时传入非负的 `budget_seconds` 和按实验顺序排列的 `time_unit`（`s, ms, min, h`），附带实际时间、来源位置和预算选中标记 |
| GET | `/api/experiment-details` | 返回按实验 ID 索引的档案对象 |
| PUT | `/api/experiment-details/{key}` | 按实验 ID 替换档案。字段有 `group`、`labels`、`notes`、`code_version`、`environment`、`parameters`、`link_seed`、`fold`、`resampling_seed`、`archived` |
| POST | `/api/experiment-details/ranking` | 提交 `runs`（1 至 8 项）、`metric`、`direction`（`min` 或 `max`）、`mode`（`best`、`last` 或 `epoch`）。指定轮次时传 `epoch`。返回含 `id`、`name`、`value` 和 `source` 的排名，空值排在末尾 |

每份实验日志最多 10 MiB。数据集、训练种子和评估设置未填写时省略，返回值为 `null`。epoch 和训练种子使用 0 至 2⁵³−1 的整数，保留原有编号。训练种子 `seed`、链路种子 `link_seed` 和重采样种子 `resampling_seed` 分别存储。

| 格式 | 导入与定位规则 |
| --- | --- |
| CSV | UTF-8，可带 BOM。唯一的 `epoch` 列加至少一个数值指标，表头去掉两端空格后区分大小写。行列从 1 起算，表头和空行都计入物理行号，多行字段取记录起始行 |
| XLSX | 第一张工作表的首个非空行作表头，轮次列用 `epoch` 或 `step`。`raw_header` 标出工作表、数据单元格和表头坐标，`raw_row` 为解码后的行数据 |
| JSONL、NDJSON | UTF-8，每行一个对象，读取 `epoch` 或 `step`。嵌套字段按点号展开，`column` 是展开后的字段序号。缺失字段没有序号 |
| TensorBoard | 文件名含 `tfevents`，同一步的多个标量合并为一条观测。`Row.line` 为该步首条标量所在事件。按指标查询 `Source` 才能得到准确的事件序号与事件内标量序号。`raw_row` 含解码内容和文件字节偏移 |

同一日志至少有一个有效数值。表格和 JSONL 的轮次唯一，TensorBoard 的 step 与标签组合唯一。CSV 空单元格、`NaN`、`N/A` 和 `null` 映射为缺失，数值 0 会保留。CSV 表头重复、列数不符、数值列含非数值文本、无穷或数值越界均返回 422。

```ts
type Run = {
  id: number
  name: string
  filename: string
  sha256: string
  dataset: string | null
  seed: number | null
  evaluation: string | null
  created_at: string
  row_count: number
  metrics: string[]
}
type Row = { epoch: number; line: number; values: Record<string, number | null> }
type Detail = Run & { rows: Row[] }
type Source = {
  filename: string
  sha256: string
  epoch: number
  line: number | null
  column: number | null
  metric: string
  value: number | null
  raw_header: string
  raw_row: string
  raw_value: string
}
```

假设合成示例 Augment 与 Baseline 的 ID 分别为 1 和 2。下列请求可核对 Augment 第 74 轮的原始值 `0.7030`，再导出两次实验。指标名中的斜线和括号已编码。

```http
GET /api/runs/1/source?epoch=74&metric=metrics%2FmAP50-95%28B%29
GET /api/export.csv?run_id=1&run_id=2&metric=metrics%2FmAP50-95%28B%29
```

CSV 列顺序为 `run_id,name,dataset,seed,evaluation,epoch,metric,value,filename,line,column,sha256`。每个实验按实际存在的轮次输出，缺失值及没有来源的位置留空。文本列中以公式符号起始的内容会加单引号前缀。

## 绘图与图表版本

`Plot` 的必填字段为共同指标 `metric` 与 `series`。后者包含 1 至 8 个不同的实验，每项用 `id` 指定实验，可加 `label` 和 `group`。启用 `grouped` 后按相同非空组名汇总。下例按每个实验的三个连续轮次做滑动平均，再统计各轮组均值与样本标准差。

```json
{
  "metric": "score",
  "series": [{ "id": 1, "group": "A" }, { "id": 2, "group": "A" }],
  "kind": "line",
  "grouped": true,
  "normalize": false,
  "smoothing": 3
}
```

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| POST | `/api/plots/preview` | 提交 `Plot`，返回 Base64 编码的 SVG `image`、图形坐标 `scale`、统计表 `statistics` 与 `warnings` |
| POST | `/api/plots/trace` | 查询 `run_id`，正文为 `Plot`。返回该系列逐轮的 `epoch`、原始值 `raw` 和处理值 `processed` |
| POST | `/api/plots/export` | 在 `Plot` 上增加 `format`，支持 `svg`、`pdf`、`png`、`tiff` 和 `xlsx`。返回文件 |
| GET, POST | `/api/plots/saved` | 查询全部版本或提交 `{name, config}`。`config` 为 `Plot`，同名保存递增 `version` |
| GET | `/api/plots/saved/{plot_id}` | 按独立版本 ID 返回 `id, name, version, created_at, metric, config, sources` |
| GET | `/api/plots/saved/{plot_id}/image` | 获取该版本保存的 PNG 字节 |
| GET, POST | `/api/plots/styles` | 查询样式或提交 `{name, appearance}`。保存尺寸、DPI、线宽、字体、图例、网格和配色，独立于实验数据和统计选项 |
| PUT, DELETE | `/api/plots/styles/{key}` | 替换、重命名或删除指定样式。名称冲突返回 409 |

`kind` 取 `line`、`scatter`、`heatmap`、`bar` 或 `box`。柱状图和箱线图按 `summary` 选取 `last`、`mean`、`max`、`min` 或 `epoch`，最后一种另传轮次。绘图的 `last` 取最后有效值，档案排名的 `last` 取最后记录轮次，后者可能缺失。

`normalize` 启用逐实验 Min–Max 归一化，随后按 `smoothing` 窗口做滑动平均，取值 1 至 101，默认 1。样式字段包括 `title`、`xlabel`、`ylabel`、`palette`、`legend`、`grid`、`markers`、`font_size`、`line_width`。`width` 和 `height` 以英寸计，`dpi` 取 96、150、300 或 600，栅格图最多 3200 万像素。

分组预览按实际参与计算的样本返回轮次范围 `epoch_range`、独立性判断和原因。重复文件、重复训练种子、不同折次或评估条件冲突时保留描述统计，`sem` 和 `ci95` 返回 `null`。样本设置和来源见[绘图指南](../guides/plotting.md)。

## 项目、分类与计划

另见[项目首页和工作台](projects-api.md)，了解按版本记录的阅读进度、项目资源和训练任务关联。

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| GET, POST | `/api/projects` | `trash=true` 查回收站。创建需要 `name`，可选 `description`、`color`、`archived`、`run_ids`、`tag_ids`、`paper_ids` |
| GET, PATCH, DELETE | `/api/projects/{key}` | 查询、局部修改、移入回收站。已在回收站的项目可带 `permanent=true` 永久删除 |
| POST | `/api/projects/{key}/restore` | 恢复项目 |
| GET, POST | `/api/tags` | 查询标签，创建时传 `name` 和可选 `color` |
| PATCH, DELETE | `/api/tags/{key}` | 修改或删除标签 |
| GET, POST | `/api/folders` | 查询文件夹，创建时传 `name` 和可选 `parent_id` |
| PATCH, DELETE | `/api/folders/{key}` | 修改名称、调整父级或删除文件夹 |
| GET, PUT | `/api/planning/preferences` | 读取或保存 `theme`（`system`、`light`、`dark`）与 `collapsed` |
| GET, POST | `/api/planning/tasks` | 查询或创建任务。必填 `title`，可选 `project_id`、`stage`、`due`（日期）、`done` |
| PUT, DELETE | `/api/planning/tasks/{key}` | 替换或删除任务 |
| GET, PUT | `/api/glossaries/{key}` | 按项目 ID 读写术语表。使用 `editing=true` 读取含 `revision` 的原文。写入 `{body, expected_revision, paper_id}` 保留前后空白和换行，修订冲突返回 409。`paper_id` 用于核对项目关联，仅提交 `{body}` 兼容旧客户端 |

## 文献、版本和引用

[跨 PDF 全文检索](fulltext-api.md)说明了原文与已存译文的筛选范围、正文缓存、按页命中、断点续提取和译文摘要。

[文献检索与批量处理](library-api.md)说明了按页查询、跨页选择、批量导入和导出。[批注总览](annotations-api.md)说明了跨论文检索、批量标记与跨版本复制。

项目和文献的 PATCH 可单独提交变更字段。提交关联 ID 数组会替换该组关联，空数组清空，省略则保留。

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| GET, POST | `/api/papers` | 查询支持 `project_id, folder_id, tag_id, run_id, q, trash, favorite`。创建需 `title`，可选 `authors, year, doi, arxiv_id, journal, abstract, url, notes, status, page, favorite, project_ids, folder_ids, tag_ids, run_ids` |
| GET, PATCH, DELETE | `/api/papers/{key}` | 查询、编辑、移入回收站。`status` 取 `unread`、`reading`、`read`，`version_id` 选择当前 PDF。回收站内可用 `permanent=true` 永久删除 |
| POST | `/api/papers/{key}/restore` | 恢复文献。恢复已合并的来源条目会撤销对应合并 |
| POST | `/api/papers/import` | 表单提交 PDF `file`，可选 `project_id, folder_id, title`。`paper_id` 指定目标题录，`expected_sha256` 校验预览后文件未变。重复文件返回 `duplicate=true`，不能将另一篇论文的相同附件转入此题录 |
| POST | `/api/papers/{key}/versions` | 表单 `file` 新增 PDF 版本，返回更新后的文献 |
| GET | `/api/papers/{key}/pdf` | 查询 `version_id` 获取指定 PDF，默认当前版本 |
| GET, POST | `/api/papers/{paper_id}/annotations` | 按 `version_id` 查询或创建批注。正文字段为 `page, version_id, kind, text, quote, color, rects`，类型为 `highlight`、`note` 或 `underline`，每个矩形含四个坐标 |
| PATCH, DELETE | `/api/annotations/{key}` | 编辑或删除批注。批注绑定原 PDF 版本 |
| GET, POST | `/api/papers/{paper_id}/attachments` | 列出附件或表单上传 `file`。单份附件和 PDF 上限均为 100 MiB |
| GET, DELETE | `/api/attachments/{key}` | 下载或删除附件 |
| GET, POST | `/api/papers/collections` | 查询智能收藏夹或提交 `{name, filters}`。可保存 `search, view, order, project, folder, tag, author, year_from, year_to, status, tags`。年份含首尾，多个标签取交集 |
| DELETE | `/api/papers/collections/{key}` | 删除智能收藏夹 |
| POST | `/api/papers/batch-tags` | `tag_id, paper_ids, mode`，模式为 `add` 或 `remove`，返回 `changed` |
| GET | `/api/papers/duplicates` | 获取疑似重复的候选文献对 |
| POST | `/api/papers/merge` | `keep_id, source_id, confirmed=true`，返回合并后保留的条目 |
| GET | `/api/bibliography/lookup` | 查询 `identifier`，按 DOI 或 arXiv 标识联网取回元数据 |
| POST | `/api/bibliography/preview` | 只读解析用户选择的 `file`。返回 `kind, sha256`，书目附 `entries` 和附件名，PDF 附标题、DOI、arXiv 编号、现有归属及候选题录。书目中的附件路径仅用于提取文件名 |
| POST | `/api/bibliography/import` | 表单 `file` 最大 10 MiB，可选 `project_id, folder_id, expected_sha256` 和 `targets`（原始书目下标到已有题录 ID 的 JSON 映射，下标从 0 开始）。查询参数 `with_ids=true` 时附原顺序的 `paper_ids`，文件摘要变化返回 409 |
| GET | `/api/bibliography/export` | `format` 可选 `bibtex`、`ris`、`json`、`csl-json`。可按 `project_id, folder_id` 或重复的 `paper_id` 筛选 |
| POST | `/api/capture/import` | 导入浏览器本地收件箱，返回新增数 `count` 和失败数 `failed` |

## 阅读、翻译与后台任务

页码从 1 起算。`language` 可选中文、英文、日文、德文或法文，默认中文。

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| GET, PUT | `/api/reading/{paper_id}/{version_id}/pages/{page}` | [读取和校订页文字](ocr-api.md)。读取时可传 `editing=true` 获取 `revision`，更新时带 `expected_revision` 校验原文。支持旧版 `{body}` |
| GET | `/api/reading/{paper_id}/{version_id}/paragraphs/{page}` | 返回阅读顺序、栏位、段落原文和定位矩形，OCR 纯文本不带矩形 |
| GET | `/api/reading/{paper_id}/{version_id}/search` | 查询 `q`，返回匹配页码及片段 |
| POST | `/api/reading/{paper_id}/{version_id}/translate` | 提交 `page`，可选 `language, project_id, refresh`。有 `selection` 时直接返回 `translated`，否则返回任务，`all_pages=true` 请求全文，`paragraphs=true` 逐段翻译。全文请求可同时传 `fill_missing=true` 补齐未译页和原文变化页 |
| GET | `/api/reading/{paper_id}/{version_id}/translations` | 查询 `language`，每页取最近更新的译文。校订时加 `editing=true` 和可选 `project_id`，逐页返回草稿作用域 `context_id`、当前校验值 `revision` 和 OCR 原文变化标记 `source_changed` |
| PUT | `/api/reading/{paper_id}/{version_id}/translations/{page}` | 提交 `fingerprint, translated, language`。阅读器同时提交与查询一致的 `project_id` 和 `expected_revision`（上次读取的 `revision`），原文、译文或翻译设置变化时返回 409，保留工作库现有内容。省略校验值兼容旧客户端 |
| GET | `/api/reading/{paper_id}/{version_id}/export` | 查询 `language` 和必填的 `format`，支持 `paired`（对照 PDF）、`docx`（可编辑双语表）、`pdf`、`md`、`txt`。检测到原文变化时返回 409。显式传入 `current_only=true` 只导出来源仍匹配的页，保留原页码。无匹配页时返回 409 |
| GET | `/api/work/{job_id}` | 返回 `id, state, current, total, message, result` |
| GET | `/api/work/{job_id}/events` | `text/event-stream`，约每半秒发送一条任务状态，终态后结束 |
| POST | `/api/work/{job_id}/{action}` | `action` 取 `pause`、`resume`、`cancel`，任务在检查点响应操作 |

## 科研助手、笔记与报告

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| GET, PUT | `/api/model` | 读取或配置 `url, model, glossary`。保存时可提交 `key`，`clear_key=true` 清除凭据。响应包含 `configured, key_saved` |
| POST | `/api/model/check` | 向配置的模型发送连接测试，成功返回 `{"ok":true}` |
| GET, POST | `/api/assistant` | 查询最近 100 条记录，或提交 `question`，可选 `project_id, papers, runs, metric, training_log` 或单独指定 [`reading` 选段](reading-questions-api.md)。默认本地检索，`generate=true` 将问题和编号证据交给配置的模型。返回回答、`evidence`、原项目 `project_id` 和 `details`。`comparisons` 保存最多 8 次实验的最终轮差值和条件差异，`checks` 记录模型回答的引用编号及数字核对提示 |
| GET | `/api/assistant/catalog` | 按 `project_id, q, page` 查提问或回答。返回每页 20 条标题摘要，支持查看 100 条以前的分析 |
| GET, DELETE | `/api/assistant/{key}` | 读取一条完整回答、引用与核对结果，或删除此记录及引用快照。已保存的报告仍可打开 |
| GET, POST | `/api/documents` | 按 `kind, project_id` 查询。创建需 `kind`（`note` 或 `report`）和 `title`，可选 `body, project_id, papers, runs, tags, evidence` |
| GET | `/api/documents/catalog` | 按 `kind` 分页列出笔记或报告摘要，每页 20 项。支持正文与标题关键词 `q`、`tag_id`、`project_id`、`page`。可选 `focus=0` 附上当页第一篇的正文，正整数则指向指定 ID，同类型之外或记录已删除时 `active` 为空 |
| POST | `/api/documents/references` | 传入所选文献 `ids`，按第一次出现的顺序生成参考文献条目。已合并或删除的文献返回 409 |
| GET | `/api/documents/sources` | 以 `kind=note` 或 `job` 查找可引用的本地笔记与任务，支持 `q, page, project_id, exclude_id`，每页 8 项摘要 |
| GET, POST | `/api/documents/sources/notes/{key}/{version}` | GET 读取指定版本的正文、标题和快照摘要。POST 提交 `start, end, sha256`，按 Unicode 码点取左闭右开范围内的原文，最多 4,000 字，返回含版本定位的证据 |
| GET | `/api/documents/sources/jobs/{job_id}` | 读取本地任务名称、编号、记录状态和已有代码版本标识并生成引用。无远程请求 |
| GET, PUT, DELETE | `/api/documents/{key}` | 读取、替换或删除文档。更新传正文中的 `version`，删除可传查询参数 `expected_version`。版本冲突返回 409 |
| GET | `/api/documents/{key}/export` | 查询 `format`，支持 `md`、`pdf`、`docx`，导出时附上文档证据 |
| GET | `/api/documents/{key}/versions` | 查询历史记录，返回版本号、保存时间、恢复来源版本和快照摘要 |
| GET | `/api/documents/{key}/versions/{version}` | 获取历史正文 `document` 和当时的资料快照 `sources` |
| GET | `/api/documents/{key}/versions/{version}/export` | `format=md, docx, pdf` 导出旧稿，`format=json` 返回与版本 SHA-256 对应的原始字节 |
| POST | `/api/documents/{key}/versions/{version}/restore` | 提交当前 `expected_version`，把历史内容恢复为新版本 |
| POST | `/api/figures` | 表单上传 PNG 或 JPEG `file`，最多 12 MiB、2400 万像素，返回 `id, sha256` |
| GET | `/api/figures/{key}` | 读取文档插图，正文用 `![图题](rf-image:编号)` 引用 |

## 服务器与远程训练

[训练启动记录](training-context.md)说明 `cuda_visible_devices` 的继承、隐藏和指定顺序语义，以及任务如何保存启动程序、主机信息和代码复用来源。

[外部进程与网络采样](monitor-api.md)列出按 PID 接入、核对身份、续读日志与移除本地观察记录的接口。

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| GET, POST | `/api/servers` | 查询配置或提交 `name, host, username`，`port` 默认 22 |
| GET, POST | `/api/servers/training-draft` | GET 返回当前模型与 `ETag`。POST 使用 `If-Match` 和 `{template, goal}` 获取经模板校验的数值建议。地址或模型变更返回 412，应用草稿与确认训练分开操作 |
| DELETE | `/api/servers/{key}` | 删除配置，尚有未结束任务时返回 409 |
| POST | `/api/servers/{key}/sample` | 发起只读采样，返回 CPU、内存、磁盘、GPU 和时间 |
| GET | `/api/servers/{key}/samples` | 读取本地历史，按采样顺序保留最近 240 条 |
| POST | `/api/servers/{key}/preview` | `files` 是相对路径到 SHA-256 的映射，可加 `rules, base_id`。返回 `upload, reuse, excluded, added, modified, removed` |
| GET, POST | `/api/servers/{key}/jobs` | 查询任务或表单提交。`config` 为 JSON 字符串，包含 `name, template`（`python` 或 `yolo`）及适用的 `entry, executable, arguments, git_commit`。确认字段为 `confirmed=submit`，可传 `files` 和 JSON 字符串 `manifest` |
| POST | `/api/servers/{key}/jobs/{job_id}/refresh` | 刷新指定训练任务的状态 |
| POST | `/api/servers/{key}/jobs/{job_id}/detach` | 提交 `{"confirmed":"detach"}`，重新核实服务记录缺失后结束本地跟踪并返回任务。确认字段无效返回 422，当前状态不为 `missing` 或复核发现状态变化返回 409。保留远程进程与已有实验，不自动重试 |
| POST | `/api/servers/{key}/jobs/{job_id}/log` | 获取训练日志末尾最多 16 KiB |
| POST | `/api/servers/{key}/jobs/{job_id}/follow` | 首次传 `{}`，随后带回 `cursor, stamp`。返回任务、日志增量、新位置、重置标记 `reset` 和剩余标记 `more` |
| POST | `/api/servers/{key}/jobs/{job_id}/verify` | 按原清单核对远端代码，返回 `matches, changed, missing, redirected` |
| POST | `/api/servers/{key}/jobs/{job_id}/results` | 提交任务目录下的相对 `path`，可带 `dataset, evaluation, seed`，按实验导入规则创建本地 `Run` |
| POST | `/api/servers/{key}/jobs/{job_id}/{action}` | `action` 为 `stop` 或 `retry`，正文须含 `{"confirmed":true}` |

## 大型工作库传输

所有文件块都留在本机。新建传输时返回的 `id` 在路径中写作 `key`。闲置十分钟后，临时副本会过期。

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| POST | `/api/backups/transfers` | 传入字节数 `size`（最多 8 GiB），返回 `id, chunk_size` |
| PUT | `/api/backups/transfers/{key}/chunks` | `offset` 从 0 开始，正文为最多 4 MiB 的二进制块。成功后用 `received` 作为下次偏移 |
| POST | `/api/backups/transfers/{key}/preview` | 核对完整文件、重建本地库并封存，返回版本、记录数量、大小和原始文件的 SHA-256 |
| POST | `/api/backups/transfers/{key}/restore` | 确认 `{sha256, confirmed: "restore"}` 后复核封存副本，创建原库恢复点并还原。返回 `previous` |
| DELETE | `/api/backups/transfers/{key}` | 取消传输并清除该任务的临时文件 |

## 备份与版本检查

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| GET, POST | `/api/backups` | 查询或新建备份，元数据为 `name, size, created_at` |
| GET | `/api/backups/{name}` | 用列表返回的备份名下载数据库快照 |
| POST | `/api/backups/{name}/restore` | 恢复指定快照，返回 `restored` 和恢复前自动备份的 `previous` |
| POST | `/api/backups/import/preview` | 表单上传 `file`（最多 100 MiB），只读预检后返回版本、条目数量、SHA-256 和十分钟内有效的 `ticket` |
| POST | `/api/backups/import/restore` | 再次上传同一文件，携带 `sha256, ticket, confirmed=restore`。完成恢复前创建原库恢复点，凭证仅可使用一次 |
| GET | `/api/updates` | 读取本机版本 `current` 和官方发布页地址 `release_url`，不联网 |
| POST | `/api/updates/check` | 手动查询官方 GitHub 发布记录。空请求或 `{}` 仅查正式版，`{"include_prereleases":true}` 同时查预览版，优先选择版本号最高且附 Windows x64 安装包的公开版本。返回 `current, latest, available, release_url`，有发布记录时附 `prerelease, installer, sha256`。无公开版本时 `latest` 为空，缺失摘要时 `sha256` 为空。若更高版本缺少安装包，`missing_installer` 标明其版本号 |

## 逐段补译和核对

向翻译接口提交 `{"page":1,"language":"中文","all_pages":true,"paragraphs":true,"fill_missing":true}`。可再传 `project_id` 指定术语表。补译不接受强制刷新或已选文字。页面是否需要补译按当前原文和目标语言判断，保留已有校订。单页开始时和读取翻译前快照时分别核对保存稿，模型运行期间出现更新会按修订冲突处理。

任务完成后，`result.preserved` 为直接保留的有效页数，`result.empty` 为无文字的页码，`result.rejected` 包含本次未通过逐页检查的 `{page, reason}`。页内标记不全等 422 错误可单独处理，连接失败、用户取消或保存冲突仍会中断本次任务。原有全文请求的结果格式保持不变。

可按[跨学科回归方法](translation-validation.md)复核双栏顺序、量值、图号和页码，并按[本机模型验收](model-evaluation.md)核对实际输出。
