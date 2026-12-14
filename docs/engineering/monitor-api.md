# Linux 主机、外部进程和训练曲线接口

`key` 指向[服务器配置](api.md#服务器与远程训练)，`watch_id` 是本地观察编号，`job_id` 对应研流提交的训练。主机采样、接入与核对进程、读取训练曲线时会连接服务器。外部观察与研流提交的训练使用独立的编号和操作。示例空间禁止连接服务器。

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| POST | `/api/servers/{key}/sample` | 读取主机 CPU、内存、磁盘、GPU、网络及采样时间 |
| GET | `/api/servers/{key}/samples` | 按时间顺序返回最近 240 次本地主机采样 |
| GET, POST | `/api/servers/{key}/watches` | GET 列出本地观察记录及最近状态。POST 提交 `name, pid, confirmed="read-only"`，可带 `log_path`，核对身份后返回 201 和 `{watch, chunk}` |
| GET | `/api/servers/{key}/watches/{watch_id}/samples` | 返回最近 240 条进程采样，从旧到新排列，包含已记录的断线与身份变化 |
| POST | `/api/servers/{key}/watches/{watch_id}/follow` | 提交原始 `pid`，可附上次返回的 `cursor, stamp, file_id`，核对后返回 `{watch, chunk}` |
| DELETE | `/api/servers/{key}/watches/{watch_id}` | 移除本地观察和采样历史，返回 204。远端进程与文件保持原样 |
| POST | `/api/servers/{key}/jobs/{job_id}/metrics` | 提交 CSV 相对路径 `path`，可带上次的 `cursor, stamp, file_id`。核对任务并读取指标，返回 `job, status` 和可用的增量 |
| POST | `/api/servers/{key}/jobs/{job_id}/snapshot` | 提交 multipart 表单 `config, file`，校验已读取的具体版本并在本地归档，返回 201 和实验摘要 |

## 采样字段

- 主机的 `sampled_at` 是本地工作台收到采样后记录的时间。`cpu` 为使用率百分比。`memory.used, memory.total` 单位为 KiB，`disk.used, disk.total, disk.free` 单位为字节，`disk.free` 取主目录所在文件系统的可用空间，扣除保留块。
- `gpus` 按设备返回 `index, name, util, used, total, free`。其中 `util` 是 GPU 利用率百分比，显存 `used, total, free` 单位为 MiB，`free` 直接来自 `nvidia-smi` 的 `memory.free`。无法获取时相应字段为 `null`，旧记录可能无 `free` 字段。接口中数值 0 表示实际测得为零。
- 主机的 `network` 是网卡记录数组，每项含 `name, rx_bytes_per_second, tx_bytes_per_second`。速率取两次读取 `/proc/net/dev` 的计数差除以实际单调时钟间隔 `network_seconds`。只列两次均可见的非回环网卡，计数回退的方向返回 `null`。旧记录可能不含网络字段。
- `watch` 含 `id, server_id, name, pid, log_path, created_at, latest`。身份核验材料留在本地数据库中。进程采样的 `sampled_at` 采用 UTC 时间，`state` 为 `observed` 时提供 Linux 状态码 `process_state`、单核百分比 `cpu`、常驻内存字节数 `rss`、线程数 `threads` 和 `gpus`。
- 每个 GPU 计算记录含 `uuid, used_mib`。仅当可确认主机 PID 命名空间且 NVIDIA 计算进程表明确匹配所选 PID 时关联显卡。空数组表示此次未匹配，`null` 表示无法核实。驱动未提供显存数值时 `used_mib` 为 `null`。
- `state` 还可为 `changed`（主机或进程身份变化）、`ended`（进程终止）、`absent`（退出或不可见）、`denied`（权限不足）或 `disconnected`（采样未完成）。进程消失不能推断训练成败。身份变化或终止后，原观察停止续读。

## 日志与续读

`log_path` 为当前 SSH 账号拥有的普通文件绝对路径，目录和文件均不可为符号链接。只有 `latest.log_status` 为 `ok` 时才返回非空的 `chunk` 对象。未选日志、暂未创建、无法读取分别为 `none`、`missing`、`unreadable`。收到空 `chunk` 或 HTTP 502 时保留先前的断点。

`chunk` 的 `log` 是 UTF-8 文本，单次最多读取 16 KiB。将 `cursor`（字节偏移）、`file_id`（设备号与 inode 摘要）和 `stamp`（文件开头与断点前各至多 128 字节的联合摘要）原样用于下次请求。`more` 表示有后续内容。首次、轮转、截短和重写分别返回 `reset_reason` 为 `initial`、`rotated`、`truncated`、`rewritten`，此时用返回文本替换原视图。正常续读时该值为 `null`。

首次核对时 PID 不可见返回 404，账号无权读取返回 403，进程身份变化或已结束返回 409。续读的 PID 与本地观察不符时返回 409。SSH 主机信任或代理配置有误时返回 412，网络或采样中断时返回 502。操作步骤见[服务器指南](../servers.md)。

## 训练曲线与版本确认

仅支持当前 SSH 账号拥有的任务目录内普通 UTF-8 CSV，最大 10 MiB。取样不跟随符号链接。`status` 为 `missing`（暂未生成文件）、`changing`（读取期间写入）或 HTTP 502 时保留断点重试。路径无效、无法读取和超过大小限制分别返回 422、409 和 413。

返回 `status=ok` 时，`block` 是最多 512 KiB 新字节的 Base64 编码。`reset_reason` 非空时先清空该文件的旧缓存，取值与进程日志相同。`cursor` 是已经读取的字节数，`cursor < size` 表示还有后续内容。`stamp` 是从文件开头到断点的 SHA-256，`file_id` 来自主机启动标识、设备号和 inode。只对同一任务与路径复用断点。

`receipt` 包含已完成记录的原始字节数 `length`、这部分的 `sha256`、`file_id`、本地 UTC 观测时间 `observed_at` 和本服务进程签发的 `signature`。训练进行时最后一行需有换行符，带引号的字段可以跨行。成功结束后允许最后一行无换行符。

锁定版本时将 `path, receipt` 和可选的 `dataset, seed, evaluation` 编码为 JSON 字符串放入 `config`，`file` 上传从第 0 字节开始的前 `length` 个原始字节。服务核对任务、路径、凭据和文件哈希，再解析入库。SSH 断线后仍可归档。切换任务、修改内容或重启本地服务使凭据无法通过校验时返回 409，需重新读取。快照的字节数、文件标识、摘要和观测时间随实验参数留存。
