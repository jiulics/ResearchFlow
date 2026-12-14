# 文献检索与批量处理接口

工作台在本地库中执行检索。前端按页读取题名、作者与分类，用户打开详情或开始编辑时再请求完整记录。下表补充[本地接口索引](api.md)的文献和书目接口。

<!-- prettier-ignore -->
| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| POST | `/api/papers/search` | 传入 `{filters, page, trash}`，返回 `page, page_size, total, stats, items`。页码从 1 开始，每页最多 50 篇 |
| POST | `/api/papers/search/count` | 传入 `{filters, trash}`，返回 `{total}`。组合筛选编辑器用它预览匹配数量 |
| POST | `/api/papers/search/ids` | 传入 `{filters}`，按显示顺序返回在库记录的 `{ids}`。匹配超过 10,000 篇时返回 422 |
| POST | `/api/bibliography/export` | 传入 `{filters, format}`，导出全部匹配的在库书目。格式可选 `bibtex`、`ris`、`json` 或 `csl-json`，默认 `bibtex` |

四个请求只读，复用同一套筛选规则。批量修改标签另行调用 `POST /api/papers/batch-tags`，传入最终确认的 ID 列表。用户切换筛选条件或排序时，界面取消原有勾选。正常翻页保留勾选。

## 标签合并

<!-- prettier-ignore -->
| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| POST | `/api/tags/merge/preview` | 传入不同的正整数 `source_id` 和 `target_id`。只读返回 `source, target, counts, fingerprint` |
| POST | `/api/tags/merge` | 传入同一对 ID、预览所得的 `fingerprint` 和布尔值 `confirmed: true`。同一事务内复核后执行，返回执行前的预览 |

`source` 是合并后移除的标签，`target` 保留原有的 ID、名称和颜色。预览的 `counts` 包含 `papers, annotations, projects, notes, reports, collections` 六组。各组的 `source` 和 `target` 统计两边各自关联的资料数，`overlap` 统计同时关联两边的资料数，`merged = source + target - overlap`。`trashed` 是来源中处于回收站的数量，已计入来源。智能收藏夹按筛选规则计数，和收藏夹所含文献的篇数无关。

确认请求应原样传回预览指纹，由 64 个十六进制字符组成。指纹包含合并方向、标签元数据、历史标签映射、资料关联和回收站状态。即使数量不变，关联对象发生变化也需重新预览。缺少确认字段、传入相同 ID 或参数类型错误会返回 422。预览时标签不存在返回 404。确认值为假、预览过期或确认时标签已移除返回 409，本次修改全部回滚。

合并同时更新智能收藏夹的 `tag` 和 `tags`，保留其余筛选条件。笔记和报告追加新版本，原版本及其校验值不变。恢复历史文档时按标签 ID 映射到现存的最终目标，已删除的目标会略过。后来创建的同名标签使用新的 ID。

## 筛选条件

`filters` 采用与智能收藏夹相同的 JSON 结构。以下请求从收藏中查找两项标签都存在、作者为 Mei Lin、年份在 2021 至 2024 年、正在阅读的文献，并要求关键词同时命中。项目与标签 ID 为示意值。

```json
{
  "filters": {
    "view": "favorite",
    "project": 3,
    "tags": [7, 9],
    "search": "visual benchmark",
    "author": "Mei Lin",
    "year_from": 2021,
    "year_to": 2024,
    "status": "reading",
    "order": "year"
  },
  "page": 1,
  "trash": false
}
```

- `view` 默认为 `all`，支持 `favorite`、`inbox` 和阅读状态快捷方式 `unread`、`reading`、`read`。如同时提供 `status`，阅读状态以它为准。`trash` 默认为 `false`，设为 `true` 后只查回收站。
- `project` 限定所属项目，`folder` 包含所有下级文件夹。`tag` 与 `tags` 合并去重，要求文献拥有全部选中标签。收件箱只含没有文件夹关联的文献。
- `search` 最多 1,000 字符，按空白分词并匹配全部词。可搜索题名、作者、年份、期刊、DOI、arXiv、来源链接、摘要、文献笔记、标签、各版 PDF 及附件文件名。检索不读取二进制内容。`author` 在单个作者内匹配，支持把 `Lin, Mei` 写作 `Mei Lin`。
- `year_from` 和 `year_to` 的取值为 1 至 9999，包含两端。启用任一端点时会排除缺少年份的文献。起始年份晚于结束年份返回 422。
- `order` 默认 `recent`，按更新时间和 ID 降序排列。`year` 按年份降序，未知年份排最后。`title` 按统一全半角与大小写后的 Unicode 顺序排列。年份或题名相同时，再按最近更新排序。

`total` 为筛选结果总数。`stats` 提供侧栏全库计数 `all, inbox, favorite, trash`。页码超出末页时回到最后有效页，无匹配时返回第 1 页和空数组。`items` 只包含列表展示字段，保留阅读页码、当前版本号、标签 ID 和公开原文链接列表 `pdf_urls`。完整摘要、笔记、版本与附件信息由 `GET /api/papers/{key}` 返回。

浏览器收藏中的可选字段 `pdf_url` 在同步时按文献和完整公开地址去重，列表和详情均返回 `pdf_urls` 数组。没有公开原文链接时返回空数组。来源网页仍使用 `url` 字段，原文链接不会生成本地 PDF 版本。操作流程见[浏览器收藏](../browser.md)。

## 导入与导出

`POST /api/bibliography/import` 使用表单上传一个书目文件。默认响应含 `imported, duplicates, papers`，后者与输入顺序一致。附加查询参数 `?summary=true` 后只返回新增和重复数量。工作台按需刷新当前页。书目与 PDF 导入都可以重复提交表单字段 `tag_id`，同时指定多个现有标签。书目文件携带的关键词一并保留。

导出时只需发送与列表相同的 `filters` 和所选 `format`。本地服务重新筛选并写出所有匹配页，可避免将数千个 ID 拼入下载地址。原有 `GET /api/bibliography/export` 继续支持指定 ID 的导出。

## 合成书目验收

安装开发依赖后，可在仓库根目录运行以下命令。浏览器测试启动独立的临时数据库，离线生成 1,200 条 CSL JSON 文献，覆盖 20 个年份分组、交叉标签、双作者、摘要、链接和中文笔记。无需账号或外部书目服务。

```powershell
uv run --project apps/api --locked pytest -q apps/api/tests/test_library_search.py
npm --prefix apps/web run build
Push-Location tests/browser
./node_modules/.bin/playwright.cmd test --config library-scale/playwright.config.js
Pop-Location
```

[浏览器用例](../../tests/browser/library-scale/papers.spec.js)记录单文件导入回复大小、刷新时列表请求的解码正文大小，以及导入、刷新和关键词筛选耗时。用例验证全库去重、跨页取消勾选后更新 1,199 篇、逐条核对导出 DOI、延迟搜索结果、非首页详情、导入时的标签选择与跨页合并撤销。[接口用例](../../apps/api/tests/test_library_search.py)另行核对层级目录、标签交集、标识符等价写法和版本归属。

同机 Chromium 生产构建验收中，首屏文献请求的 JSON 正文由 1,531,186 字节降至 16,842 字节，首次和重复导入的回复均由 1,531,226 字节降至 32 字节。两版均显示 50 行。上述大小仅统计指定接口的解码后正文，未包含页面资源、上传文件、HTTP 头或其他请求。用例只对合成样本的正文大小和结果正确性设断言，运行耗时由本机负载决定。
