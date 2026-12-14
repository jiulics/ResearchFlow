# 安装与使用研流

[在线体验](https://jiulics.github.io/ResearchFlow/)可以直接操作两条合成实验曲线。分析自己的日志，可以选择 Windows 桌面窗口或本机浏览器，两种方式共用实验库。

## 在 Windows 上运行

准备 Git、Node.js 24 或 26（含 npm）、uv 和 Microsoft Edge WebView2 Runtime。项目使用 Python 3.12 或 3.13，uv 可自动准备解释器。首次安装依赖需要联网。

```powershell
git clone https://github.com/jiulics/ResearchFlow.git
cd ResearchFlow
.\start.cmd
```

启动脚本会安装前端依赖、构建工作台并打开窗口。关闭窗口后本机服务随之退出。若已生成单文件程序，也可以直接双击 `dist/ResearchFlow.exe`。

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

## 文件格式

使用 UTF-8 编码的 CSV，最大 10 MiB。表头含唯一的 `epoch` 列和一个或多个数值指标。每个 epoch 在同一份日志中出现一次。允许带 BOM、列名前后的空格以及空行。

| CSV 中的内容 | 工作台显示 |
| --- | --- |
| 0 | 数值 0 |
| 空单元格、NaN、N/A、null | 缺失 |
| 另一实验有该轮，本次实验没有 | 未记录 |

## 保存和备份

Windows 默认实验库位于 `%LOCALAPPDATA%\ResearchFlow\researchflow.sqlite3`。数据库以明文保存导入时的文件快照、实验信息和解析结果。退出程序后复制该文件即可备份。若需自定义位置，请在启动前将 `RESEARCHFLOW_DB` 设为数据库文件的绝对路径。

删除实验会移除其本地快照和指标记录，训练目录里的原始 CSV 保持原样。
