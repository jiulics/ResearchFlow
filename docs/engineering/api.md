# 本地接口 v1

API 使用相对路径 /api，仅供本机工作台访问。JSON 中的列、行均从 1 起算，表头和空行计入物理行号。epoch 使用文件中的原值，允许从 0 起算。列名去掉首尾空格后区分大小写。

| 方法 | 路径 | 成功响应 |
| --- | --- | --- |
| GET | /api/health | {"status":"ok"} |
| POST | /api/runs | multipart/form-data，成功 201，返回 Run |
| GET | /api/runs | Run[]，新记录在前 |
| GET | /api/runs/{id} | Run 加 rows，按 epoch 升序 |
| GET | /api/runs/{id}/source?epoch=74&metric=… | Source，须对指标名做 URL 编码 |
| GET | /api/export.csv?run_id=1&run_id=2&metric=… | 一或两个实验的单指标长表，UTF-8 BOM |
| DELETE | /api/runs/{id} | 204，删除本地快照，界面须先确认 |

导入字段为 file、name（非空），以及可选的 dataset、seed、evaluation。后面三项未填时省略，服务端返回 null。文件扩展名为 .csv，编码为 UTF-8 或带 BOM 的 UTF-8，最多 10 MiB。epoch 必须唯一，epoch 与训练种子的取值均为 0 至 2⁵³−1 的整数。表中至少要有一个有效指标值。空值、NaN、N/A、null 映射为 null。重复表头、重复 epoch、缺列、多列、非数值文本、无穷或越界值都会报错。失败返回 4xx，detail 为中文说明或 FastAPI 参数错误列表。缺少实验、指标或轮次时返回 404 或 422。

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
type Row = {
  epoch: number
  line: number
  values: Record<string, number | null>
}
type Detail = Run & { rows: Row[] }
type Source = {
  filename: string
  sha256: string
  epoch: number
  line: number
  column: number
  metric: string
  value: number | null
  raw_header: string
  raw_row: string
  raw_value: string
}
```

导出列按顺序为 run_id、name、dataset、seed、evaluation、epoch、metric、value、filename、line、column、sha256。每个实验只导出原文件中存在的轮次，缺失指标值留空。用户输入的文本列防止电子表格公式被执行。
