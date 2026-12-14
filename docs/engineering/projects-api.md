# 项目首页与工作台接口

这些请求只读写当前工作区的本地数据库。项目首页采用摘要和分页列表，打开详情时再读取原文或图表。

<!-- prettier-ignore -->
| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| POST | `/api/projects/search` | 提交 `{q}`，返回全局搜索的标题和定位编号。非空查询最多 32 条 |
| GET | `/api/projects/overview` | 返回工作台计数、项目选项、最近阅读、最近实验，以及本地记录中尚未结束的训练任务 |
| GET | `/api/projects/catalog` | 传入 `view`、`q`、`page` 查询项目卡片，每页 12 项。视图取 `active`、`archive` 或 `trash` |
| GET | `/api/projects/{key}/home` | 返回项目摘要 `project`、资源计数 `counts`、最近阅读 `reading` 和待跟进训练任务 `jobs` |
| GET | `/api/projects/tasks` | 可选 `project_id`、`page`，每页 6 项，附项目内的总任务数和已完成数 |
| GET | `/api/projects/resources/{kind}` | 传入 `project_id, scope, q, page` 查询资源摘要，每页 8 项 |
| PUT | `/api/projects/{key}/resources/{kind}` | 提交 `{id, linked}` 关联或移出单项资源，返回 `linked, changed` |
| GET, PUT | `/api/projects/reading/{paper_id}/{version_id}` | 查询上次阅读的 `page, updated_at`。提交 `{page}` 记录该 PDF 版本的阅读位置 |

## 摘要与分页

工作台的 `stats` 统计进行中的项目、在库文献、标记为正在阅读的文献和已导入实验。`projects` 仅返回项目编号、名称和归档标记，作为研究计划的筛选项。最近实验只有编号、名称、文件名、数据集、行数和创建时间。最近实验、最近阅读和待跟进训练分别最多 4 条。

项目卡片按修改时间降序排列。`q` 在项目名和简介中匹配。`tasks` 和 `completed` 统计该项目的全部待办和其中已完成的待办。研究计划默认显示所有可见项目和未分配的待办，可传 `project_id` 限定项目。未完成任务排在前面，有截止日期的按日期升序排列。创建、编辑和删除复用[研究计划接口](api.md)。

分页响应都有 `items`、`total`、`page` 和 `page_size`。页码从 1 开始，超过末页时返回末页，空结果返回第 1 页的空列表。搜索词最多 500 个字符。项目移入回收站后，项目首页、关联操作和该项目的资料查询返回 404。

## 关联与定位

`kind` 可取 `papers`、`runs`、`jobs`、`plots`、`notes`、`reports`。前四种支持多项目关联。默认 `scope=linked` 列出项目已有资料，`available` 列出可新增的资料，两者都要求提供 `project_id`。在新建项目的资料选择器中使用 `scope=all` 可独立分页。笔记、报告沿用文档的单一 `project_id`，仅支持 `linked`。

例如，以下操作将一个现有训练任务加入编号为 7 的项目。

```http
PUT /api/projects/7/resources/jobs
Content-Type: application/json

{"id":"job00001","linked":true}
```

训练任务编号为字符串，其余资源使用正整数编号。传入 `linked=false` 可解除关联。重复指定相同状态时，响应中的 `changed` 为 `false`。训练任务关联只更新本地关系表，已取回的实验和已保存的图表版本分别关联。训练摘要提供服务器名称和编号、任务标识、状态、记录时间及取回结果数。待跟进列表排除本地已标为 `succeeded`、`failed`、`stopped` 的记录，保留 `unknown` 供核对。

## 阅读进度

阅读器打开 PDF 成功或页码变化时提交 `{"page":2}` 一类的请求。服务器核对文献与版本的归属，接受已合并来源的版本。文献在回收站、版本不存在或归属不符时返回 404。页码超出 1 至总页数的范围时返回 422。尚未打开的版本返回 `{"page":null,"updated_at":null}`。

每个版本单独存储上次页码和 UTC 时间。当前版本同步文献页码，将未读更新为正在阅读，并保留用户已有的已读标记。最近阅读按实际打开时间排序，每篇文献保留最近的版本，`current_id` 和 `version_id` 分别标识当前版本和上次阅读的版本。

## 全局搜索

`Ctrl+K` 使用 `POST /api/projects/search`。请求体可传最多 500 个字符的 `q`。空查询按类别各列出最近两条。输入后，标题全等、前缀命中、标题包含和其他字段命中依次排序，得分相同时交错排列不同类别。匹配时兼容全角字符和大小写，多词按空白分开，要求每个词都能命中。

范围包括项目名称、简介与标签，文献中心的关键词字段，实验名、文件名、数据集与评估设置，笔记和报告的标题与正文，图名与指标，以及仍有服务器配置的训练任务名、任务编号和服务器名。已移入回收站的项目和文献排除在结果外。

`items` 只含 `kind`、`id`、`name` 及定位需要的文献 `version_id`、图表 `version` 或训练服务器 `server_id`。例如文献条目 `{"kind":"papers","id":8,"name":"Synthetic study","version_id":12}` 可打开阅读器。训练任务结果使用本地数据库记录。

[检索用例](../../tests/browser/workbench/project-search.spec.js)在浏览器中模拟中文组词、等待结果时按回车、旧请求晚到、重新打开和键盘选择。[千篇文献用例](../../tests/browser/library-scale/finder.js)沿用[文献中心的合成样本与运行方式](library-api.md#合成书目验收)，覆盖摘要与标签联合搜索、按 DOI 重开同一条非首页文献、关闭详情后刷新。

在只导入这 1,200 篇 CSL 文献的独立工作区，原搜索框打开时调用 `papers`、`runs`、`projects`、`tags`、`documents` 五个列表接口，测得 JSON 正文合计 1,548,874 字节。相同样本下，空查询的两条近期书目为 163 字节，搜索 `visual cohort-03` 返回 32 条、2,421 字节，精确 DOI 命中一条、84 字节。该对比仅统计解码后的接口正文，结果随标题长度和库内容变化。
