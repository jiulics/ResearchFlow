# 训练启动与代码来源

在[服务器页面](../servers.md)提交训练时，研流会保存用户确认的命令、代码清单和设备设置。首次核对状态后，可对照系统服务报告的程序路径。查看本地任务列表不会重新连接服务器。

## 选择 CUDA 设备

`POST /api/servers/{key}/jobs` 的 multipart 表单包含 `confirmed=submit`、JSON 字符串 `config`，以及按需提供的 `files` 和 `manifest`。例如，上传 `fit.py` 时可使用以下配置。

```json
{
  "name": "双卡训练",
  "template": "python",
  "executable": "/opt/fit/bin/python3",
  "entry": "fit.py",
  "arguments": ["--epochs", "20"],
  "cuda_visible_devices": [2, 0]
}
```

| `config.cuda_visible_devices` | 本次用户服务的设置 |
| --- | --- |
| 省略或 `null` | 沿用 systemd 用户服务的环境，研流不读取其中的变量 |
| `[]` | 设置空值 `CUDA_VISIBLE_DEVICES=`，对遵循该变量的 CUDA 程序隐藏所有卡 |
| `[2, 0]` | 设置 `CUDA_VISIBLE_DEVICES=2,0`，保留指定顺序 |

两个训练模板都接受最多 128 个不重复的整数，范围为 0 至 2147483647。编号为 0 时仍会明确传入。负数、字符串、小数、布尔值和重复编号均在建立 SSH 连接前返回 422。

可见顺序会影响训练程序中的逻辑编号。例如，设备 2、0 都可用且程序遵循该设置时，程序内的逻辑编号 0 对应所选序列的第一张卡 2。研流保留 `device=0` 等原始训练参数。实际用卡取决于驱动、调度环境和训练代码，提交训练时不查询 GPU。

## 读懂任务记录

| 字段 | 含义与证据 |
| --- | --- |
| `argv` | 交给 systemd 的完整程序和参数。CUDA 设置单独传给服务，避免改变训练脚本参数 |
| `context.launch.requested` | 用户确认的 `argv[0]`，含默认程序名 `python3` 或 `yolo` |
| `context.launch.unit_executable` | 系统服务报告的启动程序绝对路径，尚未确认时为 `null` |
| `context.launch.cuda_visible_devices` | 提交时的设备选择，沿用环境时为 `null` |
| `context.environment` | 提交时通过固定的 `/usr/bin/uname -srm` 取得 `system, kernel, machine`。命令不可用或输出无法识别时留空 |
| `files` | 本次提交的相对路径和各文件 SHA-256，包含增量复用的文件 |
| `context.code_sha256` | 将 `files` 按路径排序、序列化为无多余空白的 JSON，再计算 SHA-256。没有代码文件时为 `null` |
| `context.code_source` | `base_job_id` 和按路径排序的 `reused_paths` 说明哪些文件沿用了上一份任务。普通上传时分别为 `null` 和 `[]` |
| `context.git_commit` | 手动填写的 Git 提交号，统一为小写。研流不读取仓库、分支或未提交改动 |

刷新状态、跟踪日志或[查看训练曲线](monitor-api.md#训练曲线与版本确认)时，研流会核对服务名称和工作目录。仅在服务已加载且工作目录相符时，才从 `ExecStart` 提取程序路径。指定绝对路径时要求完全相符，指定程序名时要求文件名相同。首次匹配后保存路径，后续核对不再请求该字段。研流不会保存 `ExecStart` 原文，也不会另行运行所选程序探测依赖。

路径说明系统服务的启动配置。它无法证明脚本是否成功启动、符号链接最终指向哪里，或 YOLO 实际加载了哪个 Python 和依赖版本。程序版本应以训练脚本自身的记录为准。旧任务若只有 SSH 采样，界面和归档保留原始来源。缺少历史记录时保持空值。

## 重试和实验归档

重试会重新校验原文件路径及各自的摘要，在新目录启动新任务。新任务沿用原参数和设备选择，`retry_of` 与 `code_source.base_job_id` 均指向被重试的任务。新记录包含全部复用路径，并重新核对主机信息和启动路径。旧任务保持原样。

直接导入结果和锁定曲线版本都会保存导入时已有的信息。实验 `code_version` 使用代码清单摘要，原始结果文件另有独立的 `sha256`。实验 `parameters` 包含任务编号、参数、结果相对路径和手填 Git 提交号。新任务还会保存 `requested_executable`、`unit_executable`、`base_job_id`、`retry_of`、`file_count` 和 `reused_file_count`。实验参数只接受标量，因此 `cuda_visible_devices` 使用 `null` 或 JSON 字符串，例如 `"[]"` 和 `"[2,0]"`。完整文件清单可按 `job_id` 回到任务查看。
