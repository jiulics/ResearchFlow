# 页文字校订与恢复

[阅读器接口](api.md)按文献、PDF 版本和从 1 开始的页码定位。客户端可以校订历史版本，操作只影响该版本对应页的本地文字缓存。原始 PDF、其他页面、批注和已保存的译文保留。

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/reading/{paper_id}/{version_id}/pages/{page}` | 读取 `body, ocr`。准备编辑时使用 `?editing=true`，同时获得 `revision` |
| PUT | `/api/reading/{paper_id}/{version_id}/pages/{page}` | 提交 `body, expected_revision`，写入 OCR 或人工校订文字并返回 `body, ocr, revision`，其中 `ocr=1` |
| POST | `/api/reading/{paper_id}/{version_id}/pages/{page}/restore-text` | 用户明确确认后提交 `expected_revision`。重新提取该页的 PDF 原生文字，返回 `body, ocr, revision`，其中 `ocr=0` |

## 保存与冲突

1. 以编辑模式读取页面。`revision` 是由 PDF 的 SHA-256、页码、文字来源和正文生成的 64 位小写十六进制摘要。即使正文相同，切换原生文字和 OCR 也会改变摘要。
2. 将读取到的 `revision` 原样放进 `expected_revision`。保存时 `body` 最长 200000 个字符，服务端会去除首尾空白。成功后使用响应中的新摘要继续编辑。旧客户端仍可只提交 `body`，此时跳过版本比对，只返回 `body, ocr`。
3. 恢复原文时必须提交摘要。纯扫描页没有原生文字，恢复后 `body` 为空字符串，仍可重新做 OCR。恢复和校订使用同一份页文字缓存，随后的页内搜索、文献全文检索和段落提取会读取更新后的内容。

校验发现页文字已改变时返回 409。客户端应保留当前输入，重新读取后让用户核对差异。恢复会在提取前和写入前分别核对，期间的并发校订优先保留。若文献与版本不匹配返回 404，页码越界、校订正文为空、摘要格式错误或提取失败返回 422。这些失败均会保留已保存的文字。
