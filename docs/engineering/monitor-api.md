# Linux 主机与外部进程采样接口

`key` 指向[服务器配置](api.md#服务器与远程训练)，`watch_id` 是本地观察编号。只有接入、手动核对和启用后的定时核对会连接服务器。外部观察与研流提交的训练使用独立的编号和操作。示例空间禁止连接服务器。

| 方法 | 路径 | 参数与结果 |
| --- | --- | --- |
| POST | `/api/servers/{key}/sample` | 读取主机 CPU、内存、磁盘、GPU、网络及采样时间 |
| GET | `/api/servers/{key}/samples` | 按时间顺序返回最近 240 次本地主机采样 |
| GET, POST | `/api/servers/{key}/watches` | GET 列出本地观察记录及最近状态。POST 提交 `name, pid, confirmed="read-only"`，可带 `log_path`，核对身份后返回 201 和 `{watch, chunk}` |
| GET | `/api/servers/{key}/watches/{watch_id}/samples` | 返回最近 240 条进程采样，从旧到新排列，包含已记录的断线与身份变化 |
| POST | `/api/servers/{key}/watches/{watch_id}/follow` | 提交原始 `pid`，可附上次返回的 `cursor, stamp, file_id`，核对后返回 `{watch, chunk}` |
| DELETE | `/api/servers/{key}/watches/{watch_id}` | 移除本地观察和采样历史，返回 204。远端进程与文件保持原样 |

## 采样字段

- 主机的 `network` 是网卡记录数组，每项含 `name, rx_bytes_per_second, tx_bytes_per_second`。速率取两次读取 `/proc/net/dev` 的计数差除以实际单调时钟间隔 `network_seconds`。只列两次均可见的非回环网卡，计数回退的方向返回 `null`。旧记录可能不含网络字段。
- `watch` 含 `id, server_id, name, pid, log_path, created_at, latest`。身份核验材料留在本地数据库中。进程采样的 `sampled_at` 采用 UTC 时间，`state` 为 `observed` 时提供 Linux 状态码 `process_state`、单核百分比 `cpu`、常驻内存字节数 `rss`、线程数 `threads` 和 `gpus`。
- 每个 GPU 计算记录含 `uuid, used_mib`。仅当可确认主机 PID 命名空间且 NVIDIA 计算进程表明确匹配所选 PID 时关联显卡。空数组表示此次未匹配，`null` 表示无法核实。驱动未提供显存数值时 `used_mib` 为 `null`。
- `state` 还可为 `changed`（主机或进程身份变化）、`ended`（进程终止）、`absent`（退出或不可见）、`denied`（权限不足）或 `disconnected`（采样未完成）。进程消失不能推断训练成败。身份变化或终止后，原观察停止续读。

## 日志与续读

`log_path` 为当前 SSH 账号拥有的普通文件绝对路径，目录和文件均不可为符号链接。只有 `latest.log_status` 为 `ok` 时才返回非空的 `chunk` 对象。未选日志、暂未创建、无法读取分别为 `none`、`missing`、`unreadable`。收到空 `chunk` 或 HTTP 502 时保留先前的断点。

`chunk` 的 `log` 是 UTF-8 文本，单次最多读取 16 KiB。将 `cursor`（字节偏移）、`file_id`（设备号与 inode 摘要）和 `stamp`（文件开头与断点前各至多 128 字节的联合摘要）原样用于下次请求。`more` 表示有后续内容。首次、轮转、截短和重写分别返回 `reset_reason` 为 `initial`、`rotated`、`truncated`、`rewritten`，此时用返回文本替换原视图。正常续读时该值为 `null`。

首次核对时 PID 不可见返回 404，账号无权读取返回 403，进程身份变化或已结束返回 409。续读的 PID 与本地观察不符时返回 409。SSH 主机信任或代理配置有误时返回 412，网络或采样中断时返回 502。操作步骤见[服务器指南](../servers.md)。
