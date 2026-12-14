# 研流 ResearchFlow

**每个实验结果，都能追到原始记录。**

[体验中文交互示例](https://jiulics.github.io/ResearchFlow/) · [产品与架构](docs/design.md) · [本地 API](docs/api.md) · [开发与验收](docs/development.md)

研流是一款面向研究生和算法工程师的本地实验工作台。导入 YOLO 的 `results.csv`，选择两次实验与一个共同指标，点击曲线核对某轮的数值，再从结果卡片回到原始 CSV 的行、列和 SHA-256。

![研流本地工作台，使用两份合成日志对比第 74 轮结果](docs/workbench.png)

## 用两分钟核对一个数字

1. 在[展示页](https://jiulics.github.io/ResearchFlow/)点击「体验示例」，选中 Augment、mAP50-95 和第 74 轮。
2. 点击「查看来源」。合成样例 `0.7030` 来自第 75 行第 2 列。下载 CSV 可自行校验哈希。
3. 打开本地工作台，在空库首页点击「载入合成示例」。也可以分别导入仓库里的 [Augment](examples/augment/results.csv) 和 [Baseline](examples/baseline/results.csv)。
4. 选择同一轮次、同一指标，核对 Baseline 的 `0.5916`。点击「导出 CSV」，得到两条各含 100 轮的记录序列，每行都有实验信息、来源行列和文件哈希。

两份数据均为演示生成，训练种子 42、Orchard-demo 和评估设置均为示例字段。数值不代表真实模型表现。公开网页只运行合成示例，分析个人日志请使用本地工作台。

## 运行本地工作台

源码运行需要 Git、Node.js 24 或经验证的 26、npm、uv 和 Python 3.12 或 3.13。uv 可管理 Python。Windows 桌面窗口还需要 Microsoft Edge WebView2 Runtime。首次安装依赖需要联网。

```powershell
git clone https://github.com/jiulics/ResearchFlow.git
cd ResearchFlow
.\start.cmd
```

Windows 上也可以双击仓库根目录的 `start.cmd`。它会准备前端、启动只监听本机的服务并打开桌面窗口，关闭窗口后服务退出。当前桌面预览版使用 pywebview 与 WebView2，构建单文件 EXE 的步骤见[开发文档](docs/development.md)。

若使用浏览器，在仓库根目录运行以下命令，打开 [http://127.0.0.1:8765](http://127.0.0.1:8765)，用 Ctrl+C 停止服务。

```sh
npm --prefix apps/web ci
npm --prefix apps/web run build
uv run --project apps/api --locked --no-dev apps/desktop/launch.py --serve --port 8765
```

## 使用自己的数据

- 上传不超过 10 MiB 的 UTF-8 CSV。允许 BOM、表头空格和空行。必须有唯一的非负整数 `epoch`，其余列为数值指标。
- 导入时填写实验名，可补充数据集、训练种子和评估设置。两个文件的指标按列名匹配，比较按 epoch 对齐。数据集或评估设置不一致、未填全时会提示。
- 空单元格、NaN、N/A、null 对应「缺失」，未出现的轮次显示「未记录」。曲线在缺失处断开。数值 0 和种子 0 均保留。
- Windows 默认数据库为 `%LOCALAPPDATA%\ResearchFlow\researchflow.sqlite3`，内含导入时的文件快照和元数据。数据库未加密。备份前先退出程序。可用环境变量 `RESEARCHFLOW_DB` 指定绝对路径。
- 删除实验会删除本地快照及关联记录，原始 CSV 不受影响。导出表格包含文件名和元数据，分享前请检查。

## 项目范围

公开基础版目前聚焦实验导入、对比、溯源和导出。Tauri 2 安装包、服务器只读监控、科研绘图模板、带来源的 AI 分析、文献检索和团队服务仍在规划中。当前工作台无需服务器或模型密钥。仓库尚未指定开源许可证，商业功能范围与定价也未确定。
