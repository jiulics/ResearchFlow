# 研流 ResearchFlow

**每个实验结果，都能追到原始记录。**

[在线体验](https://jiulics.github.io/ResearchFlow/) · [English demo](https://jiulics.github.io/ResearchFlow/?lang=en) · [Windows 预览版](https://github.com/jiulics/ResearchFlow/releases/tag/v0.4.0) · [使用指南](docs/guides/quickstart.md) · [架构设计](docs/engineering/architecture.md)

研流是一款本地优先的个人科研工作台。把论文、实验和笔记放进同一个项目，阅读时保存出处，绘图时保留数据处理步骤，写报告时可以回到具体的论文页或训练记录。

![工作台展示两次合成实验在第 74 轮的训练指标](apps/site/assets/workbench/results.png)

## 从一条曲线核对一个数字

打开[交互示例](https://jiulics.github.io/ResearchFlow/)，选择 **Augment** 和 **mAP50-95**。第 74 轮曲线上的 `0.7030` 对应 [results.csv 第 75 行](examples/augment/results.csv#L75)的第 2 列。点「查看来源」，核对原始文本和文件哈希。切换到[双语阅读](https://jiulics.github.io/ResearchFlow/#library)，还可以从笔记回到相同的实验记录。

[观看 79 秒产品演示](https://jiulics.github.io/ResearchFlow/#demo) · 画面使用实际运行的工作台和合成资料，模型与服务器采用本机模拟。

在 0.4 版工作台选择「体验完整项目」，可以[从论文的一个段落走到带曲线图的 Word 简报](docs/guides/example.md)。示例自带中英文对照文本、两份训练日志和三项研究任务。报告中的图表和引用可以逐项回查。整条流程离线可用，退出后回到个人工作库。

[双语论文 PDF](https://github.com/jiulics/ResearchFlow/releases/download/v0.4.0/ResearchFlow-bilingual.pdf) · [双语对照 Word](https://github.com/jiulics/ResearchFlow/releases/download/v0.4.0/ResearchFlow-bilingual.docx) · [查看示例简报 PDF](https://github.com/jiulics/ResearchFlow/releases/download/v0.4.0/ResearchFlow-example.pdf) · [实验简报 Word](https://github.com/jiulics/ResearchFlow/releases/download/v0.4.0/ResearchFlow-example.docx) · [0.4.0 更新与测试记录](docs/releases/0.4.md)

## 用自己的资料开始

| 任务 | 用法 |
| --- | --- |
| [收集与整理文献](docs/library.md) | 导入 PDF 目录、DOI、arXiv 和标准书目，使用标签、智能收藏夹和可撤销的合并整理资料 |
| [阅读与翻译](docs/guides/reading.md) | 选择原文、标注、提取中英文扫描文字、校订译文，导出逐页配对的双语 PDF 和可编辑 Word |
| [跟踪训练任务](docs/servers.md) | 查看 Linux 主机资源，预览同步差异，确认后提交、停止或重试训练，回传结果文件 |
| [核对实验](docs/guides/experiments.md) | 对比 CSV、JSONL、TensorBoard 和 Excel 记录，核对原始位置、训练轮次与元数据 |
| [制作科研图表](docs/guides/plotting.md) | 最多选择八次实验，保存图表各版本，导出 SVG、PDF、PNG、TIFF 和 Excel |
| [整理报告](docs/guides/reports.md) | 用本地检索或自配模型收集依据，插入图表和引用，导出 Word、PDF 或 Markdown |

![合成论文的阅读与翻译示例](apps/site/assets/workbench/reading.png)

## 安装与运行

在 [Windows x64 预览版](https://github.com/jiulics/ResearchFlow/releases/tag/v0.4.0)下载以 `-setup.exe` 结尾的安装程序。安装包自带工作台和 Python 服务，系统缺少 WebView2 时首次安装需要联网。浏览器收藏功能可按[扩展指南](docs/browser.md)单独启用。

从源码运行本机网页版需要 Git、Node.js 24 或 26 和 uv。

```sh
git clone https://github.com/jiulics/ResearchFlow.git
cd ResearchFlow
npm --prefix apps/web ci
npm --prefix apps/web run build
uv run --project apps/api --locked --no-dev apps/desktop/launch.py --serve --port 8765
```

在浏览器打开 [本机工作台](http://127.0.0.1:8765)。Windows 上也可以使用 `start.cmd` 运行源码预览窗口。构建 Tauri 安装程序见[桌面工程说明](docs/engineering/desktop.md)。

## 数据与外部服务

Windows 默认工作库位于 `%LOCALAPPDATA%\ResearchFlow\researchflow.sqlite3`。设置页支持创建与恢复备份。论文、译文、批注、实验和图表保存在本机。数据库升级前会自动备份。

中英文 OCR 使用随包语言资源。论文翻译和模型问答需要在设置中指定兼容模型服务。提交此类请求时，工作台会将相应文本、问题和检索片段交给选定服务。远程训练需要单独配置 SSH 主机。

## 工程结构

| 目录 | 职责 |
| --- | --- |
| [apps/site](apps/site) | 中英文静态产品网站与合成示例 |
| [apps/desktop](apps/desktop) | Tauri 2 桌面壳、本机服务进程与安装配置 |
| [apps/web](apps/web) | Vue 3、TypeScript、Pinia、PDF.js、ECharts |
| [apps/api](apps/api) | FastAPI、SQLite 迁移、文献解析、AsyncSSH、图表和文件导出 |
| [apps/extension](apps/extension) | Chrome 与 Edge 文献收藏扩展 |
| [examples](examples) | 两份可核对的合成日志 |
| [tests/browser](tests/browser) | 产品站和工作台 Playwright 测试 |

[溯源技术案例](docs/engineering/provenance.md) · [接口契约](docs/engineering/api.md) · [开发与验收](docs/engineering/development.md) · [版本记录](docs/releases/0.4.md) · [产品路线](docs/product/roadmap.md) · [持续集成](https://github.com/jiulics/ResearchFlow/actions)

## 许可证

基础版源码采用 [Apache License 2.0](LICENSE)。相关声明见 [NOTICE](NOTICE) 与 [第三方组件和资源](THIRD_PARTY_NOTICES.md)。
