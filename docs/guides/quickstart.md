# 安装与使用研流

[在线体验](https://jiulics.github.io/ResearchFlow/)可以直接操作两条合成实验曲线。分析自己的日志，可以选择 Windows 桌面窗口或本机浏览器，两种方式共用实验库。

## 安装 Windows x64 预览版

1. 在[发布页](https://github.com/jiulics/ResearchFlow/releases/tag/v0.4.0)下载以 `-setup.exe` 结尾的安装包及对应的 `.sha256` 文件。当前预览包未签名。可在 PowerShell 中使用 `Get-FileHash .\ResearchFlow_0.4.0_x64-setup.exe -Algorithm SHA256` 核对摘要。
2. 双击安装程序，安装完成后从开始菜单启动。系统缺少 WebView2 时需要联网安装运行时。
3. 首次体验可直接选择「体验完整项目 → 打开临时工作区」，按引导从一篇双语论文走到带图报告。退出示例后，从文献中心导入自己的 PDF。需要网页收藏时，另行解压并连接[Chrome 或 Edge 扩展](../browser.md)。

当前 [0.4.0 安装包](https://github.com/jiulics/ResearchFlow/releases/download/v0.4.0/ResearchFlow_0.4.0_x64-setup.exe) 的 SHA-256 为 `d6bfb0833758b584db0b7c5dfc62d65284835f6c3882e24fa154b00ac345124a`。

## 手动检查 Windows 更新

在「设置 → 版本与更新」点击「检查更新」，默认只查正式版。支持「包含预览版」的版本可先勾选该项，再点击「检查更新」。打开设置或切换选项都不会触发更新查询。若当前安装版没有此选项，可直接查看[官方发布记录](https://github.com/jiulics/ResearchFlow/releases)。

复制对应版本的发布页网址，在浏览器中下载列出的 Windows x64 安装包。可复制 SHA-256，或点击「选择安装包在本机校验」核对文件。若剪贴板不可用，按 Ctrl+C 复制已选中的内容。若缺少摘要，用发布页的 `.sha256` 文件和 PowerShell 核对。确认来源与摘要后再手动安装。

## 按工作内容查阅

- [体验完整项目，从双语阅读到导出 Word 简报](example.md)
- [项目首页、阅读位置和训练关联](projects.md)
- [收集、查重、批量标记和整理文献](../library.md)
- [阅读、OCR、翻译、术语、笔记与带图报告](reading.md)
- [服务器监控、代码同步、训练与回传](../servers.md)
- [训练日志、Excel 和原始记录](experiments.md)
- [科研图表、统计口径和版本保存](plotting.md)

## 在 Windows 上从源码运行

准备 Git、Node.js 24 或 26（含 npm）、uv 和 Microsoft Edge WebView2 Runtime。项目使用 Python 3.12 或 3.13，uv 可自动准备解释器。首次安装依赖需要联网。

```powershell
git clone https://github.com/jiulics/ResearchFlow.git
cd ResearchFlow
.\start.cmd
```

启动脚本会安装前端依赖、构建工作台并打开窗口。关闭窗口后本机服务随之退出。此入口用于源码预览。独立安装版使用 Tauri 2，打包和验收步骤见[桌面工程说明](../engineering/desktop.md)。

## 在浏览器中运行

在仓库根目录执行以下命令。启动后访问 [本地工作台](http://127.0.0.1:8765)，按 Ctrl+C 结束服务。

```sh
npm --prefix apps/web ci
npm --prefix apps/web run build
uv run --project apps/api --locked --no-dev apps/desktop/launch.py --serve --port 8765
```

## 比较两次训练

1. 点击「导入实验」，选择训练目录中的 `results.csv`。填写实验名、数据集、训练种子和评估设置。对另一次训练重复操作。首次打开时也可点击「载入合成示例」。
2. 在实验列表中勾选两项，从下拉菜单选择共同指标。点击曲线或输入 epoch，读取同一轮次的两个值。
3. 在结果卡片点击「查看来源」。面板会显示原始表头、所在行、列序号和文件哈希。第 1 行通常是表头，空行也计入行号。
4. 点击「导出 CSV」。导出的每一行对应一次实验中的一轮记录，包含当前指标与来源字段。

## YOLO CSV 格式

使用 UTF-8 编码的 CSV，最大 10 MiB。表头含唯一的 `epoch` 列和一个或多个数值指标。每个 epoch 在同一份日志中出现一次。允许带 BOM、列名前后的空格以及空行。

| CSV 中的内容 | 工作台显示 |
| --- | --- |
| 0 | 数值 0 |
| 空单元格、NaN、N/A、null | 缺失 |
| 另一实验有该轮，本次实验没有 | 未记录 |

## 保存和备份

Windows 默认实验库位于 `%LOCALAPPDATA%\ResearchFlow\researchflow.sqlite3`。数据库以明文保存导入的文件、文献、译文、笔记、实验和图表。使用「设置 → 创建备份」保存当前快照，或者关闭工作台后复制整个数据目录。恢复备份会用备份中的内容替换当前工作库。系统凭据库中的密钥独立存储。若需自定义位置，请在启动前将 `RESEARCHFLOW_DB` 设为数据库文件的绝对路径。

删除实验会移除其本地快照和指标记录，训练目录里的原始 CSV 保持原样。
