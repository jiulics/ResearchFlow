# 论文批注与标签接口

批注总览按当前在库文献汇总所有版本，阅读器按指定 PDF 版本取批注。请求约定见[本地接口](api.md)，文献与标签管理见[文献接口](library-api.md)。

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| GET | `/api/annotations` | 可选 `q`、`kind`、`tag_id`、`untagged`、`paper_id`、`project_id`、`order`、`page`。返回 `page, page_size, total, paper_count, items`。每页 30 条，页码从 1 起，超出末页时返回末页 |
| POST | `/api/annotations/batch-tags` | 传 `annotation_ids`、`tag_id` 和 `mode`（`add` 或 `remove`），返回实际增删的关联数 `changed`。每次 1 至 10,000 个 ID，重复 ID 只算一次，已有关系不重复添加。列表中存在已删除批注或回收站文献时返回 409，整批保持原样 |
| POST | `/api/annotations/{key}/copy` | 传同篇文献的另一份 `version_id` 和目标 `page`。创建一条有独立标签的笔记，返回 201 和新批注。目标页不绘制旧版的选区 |
| GET | `/api/annotations/{key}/origin` | 用复制后生成的批注 ID 获取最初的 `paper_id, version_id, page, rects, sha256, filename, source_id`。原批注被删除后 `source_id` 为空，仍可按快照回到原版。来源 PDF 不在库时返回 404 |

## 查询与定位

- `q` 对题名、摘录、备注和批注标签名进行 Unicode 规范化和大小写折叠，空白分隔的词需全部命中。百分号按原字符查找。`kind` 可选 `highlight`、`underline`、`note`。用 `untagged=true` 查看未整理的批注。
- `order=recent` 默认按最近更新排序，`order=paper` 按题名、版本、页码排列。`paper_count` 为筛选后的在库文献数。合并文献后，`paper_id` 保留原归属，`reader_id` 指向可阅读的合并记录，`current_version_id` 用来区分现版和其他版本。
- 阅读器定位链接为 `#/reader/{reader_id}?version={version_id}&page={page}&annotation={id}`。没有 PDF 版本的书目笔记可在批注总览查阅。复制笔记的来源链接按 `origin.paper_id`、`origin.version_id` 和 `origin.page` 进入阅读器，并通过 `origin={id}` 查询复制时的坐标。坐标按页面左上角归一化，顺序为横坐标、纵坐标、宽、高。
- 单篇的创建和编辑接口支持 `tag_ids`。编辑时省略会保留当前标签，空数组会移除全部标签。批注与文献共用标签名称和颜色，关联关系独立。批注返回 `tag_ids` 和 `origin`。直接创建的批注或来源不可用时，`origin` 为 `null`。
