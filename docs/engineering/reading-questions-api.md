# 选段问答和分析记录

[助手接口](api.md)在本机解析阅读器提交的段落位置。客户端给出一组有序的引用，服务端按文献与版本关系取回 PDF 或校订后的 OCR，重新核对每段的 SHA-256。模型实际收到的是服务端核对后的原文。

## 指定选段

向 `POST /api/assistant` 提交 `question`、`generate` 和 `reading`。其中 `reading` 包含以下字段。

| 字段 | 含义 |
| --- | --- |
| `paper_id`、`version_id` | 文献和 PDF 版本的正整数 ID，允许指定历史版本 |
| `page` | 从 1 开始的页码 |
| `paragraphs` | 按引用顺序排列，每项包含起始为 1 的 `index` 和 64 位小写十六进制 `digest` |

从 `GET /api/reading/{paper_id}/{version_id}/paragraphs/{page}` 的 `items` 获取原文和段号。先把 `original` 规范化为 NFC，去除首尾空白并将连续空白替换为一个空格，然后计算 UTF-8 字节的 SHA-256。Python 示例可参见[模型验收脚本](../../scripts/verify_local_model.py)。

一次请求限同一页内 1 至 8 个不同段落，合计最多 16000 字符。指定选段时，其他检索范围、指标和日志均应留空。索引越界或原文变化返回 409，刷新段落后可重新选择。指定的 PDF 不存在或与文献无关时返回 404。

## 保存和回看

- `generate=false` 保存原文摘录及出处。`generate=true` 使用配置的模型服务，并附带引用和数字核对结果。
- `details.reading` 保留所选范围。`evidence` 保留逐段文字、出处和带版本、页码、段落摘要值的相对路径。
- `GET /api/assistant/catalog` 在问题和回答中做 NFKC 规范化、忽略大小写的字面搜索，支持项目过滤，按新到旧返回 `items, page, page_size, total`。选择记录后由 `GET /api/assistant/{key}` 取完整内容。兼容入口 `GET /api/assistant` 仍返回最近 100 条完整记录。
