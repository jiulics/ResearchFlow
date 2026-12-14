# 文献库 PDF 全文检索接口

全文检索仅访问本地库。两个请求共用[文献筛选条件](library-api.md#筛选条件)，范围为匹配的在库文献及其当前 PDF。未上传 PDF 的文献、历史版本与回收站中的文献均不参与。合并后的主记录若采用另一条文献的 PDF，结果会返回可供阅读器打开的主记录 ID 和实际版本 ID。

<!-- prettier-ignore -->
| 方法 | 路径 | 请求与返回 |
| --- | --- | --- |
| POST | `/api/papers/fulltext/search` | 传入 `{filters, q, page, source, language}`，返回 `{coverage, total, page, page_size, items}`。可检索已缓存的原文或已保存的译文 |
| POST | `/api/papers/fulltext/cache` | 传入 `{filters, after}`，返回 `{next, processed, failed}`。每批最多补齐一篇 PDF 中的 32 个缺页，只提取原生文本 |

## 检索和覆盖量

`filters` 默认为空对象。`filters.search` 沿用文献中心的书目关键词，`q` 单独指定要在 PDF 正文中查找的短语。例如，下面的请求在 2021 年以来、已收藏且具备指定标签的文献里查找一个短语。

```json
{
  "filters": { "view": "favorite", "tags": [7], "year_from": 2021, "order": "year" },
  "q": "validation split",
  "page": 1
}
```

- `q` 默认为空，最多 1,000 个字符。查询和正文均采用阅读器的 NFKC 规范化，去除软连字符及相邻汉字间的空白，其他连续空白折叠成单个空格。忽略大小写，按字面匹配，保留命中处的原有大小写。
- 空查询只统计覆盖量，返回空列表。没有匹配时也会返回覆盖量。检索不写入原文缓存，不启动 OCR 或翻译模型。
- `coverage.papers` 是符合条件且有当前 PDF 的文献数，`pages` 是这些 PDF 的总页数。`source` 默认为 `original`，检索原文时不会打开 PDF。`cached` 包含已缓存空页，`empty` 为其中没有文字的页数。剩余待处理页数为 `pages - cached`。
- 每个命中页只返回首个匹配。`total` 统计命中页数。结果按文献筛选的排序规则排列，同一 PDF 内按页码升序。`page` 从 1 开始，超出末页时返回末页，`page_size` 固定为 20。
- 每项含 `paper_id, version_id, title, page, ocr, before, match, after`。项内的 `page` 为 PDF 页码，从 1 开始。`ocr` 标识已保存的 OCR 文本。规范化后的上下文分别最多 42 和 60 个字符。界面应将三段文字按纯文本显示，单独突出 `match`。

## 检索已保存的译文

指定 `source: "translation"` 后，`language` 可选中文、英文、日文、德文、法文，默认中文。例如，以下请求在项目 3 的当前文献中查找中文译文。

```json
{
  "filters": { "project": 3 },
  "source": "translation",
  "language": "中文",
  "q": "验证集"
}
```

- 按当前 PDF、页码和目标语言选取最新保存稿，包含用户保存的校订。同一时间以 SQLite 的 `rowid` 较大者为准。最新稿为空白或原文已更新时，跳过该页，不回退到历史稿。
- `coverage.cached` 为原文仍匹配的非空已译页数，`stale` 单列原文已更新的译文页数，`empty` 固定为 0。原文检索的返回中不含 `stale`。
- 每项增加 `language` 和 `translation_hash`。后者对保存的整页译文直接按 UTF-8 编码计算 SHA-256，返回小写十六进制。打开阅读器时可用它核对译文是否又被修改。片段仍按规范化后文本返回，`ocr` 指原文是否来自已保存的识别结果。
- 与阅读器一样，逐段翻译可依据 PDF 文件摘要和页码匹配未缓存的原生页。若缓存的原生文字和译文所用原文可能仅有排版顺序差异，检索会按需打开该 PDF 核对段落顺序，每份 PDF 在一次请求内最多打开一次。

## 分批补齐文本

首次请求可只传 `{"filters": {}}`。如果响应的 `next` 含游标，下次请求保持相同的筛选条件，将游标原样作为 `after` 传回。以下示例从文献 12 的第 32 页之后继续。

```json
{
  "filters": {},
  "after": { "paper_id": 12, "page": 32 }
}
```

按文献 ID、页码升序处理。已缓存的页（包括空页及已保存的 OCR）会跳过。每批只打开一次 PDF。提取后再次核对筛选范围、文献归属、当前版本和 SHA-256。期间若用户完成了 OCR 或修改了识别结果，以已保存的内容为准。

`processed` 统计本批结束时已成功缓存的页，包含空页及并发写入的 OCR。`failed` 统计读取失败或版本、范围已失效的页。游标按本批最后尝试的页推进，失败页留待下一轮重试。收到 `next: null` 时本轮结束。

停止时无需取消任务，客户端停止请求下一批即可。再次开始或更换筛选条件时省略 `after`，已写入的页面会在新一轮自动跳过。若需检索只有图像的扫描页，可先在阅读器中手动执行 OCR 并保存识别结果。
