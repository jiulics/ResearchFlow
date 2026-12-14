# 研流 ResearchFlow

**每个实验结果，都能追到原始记录。**

[在线体验](https://jiulics.github.io/ResearchFlow/) · [安装指南](docs/guides/quickstart.md) · [架构设计](docs/engineering/architecture.md) · [开发指南](docs/engineering/development.md)

研流把 YOLO 训练日志整理成可交互的实验记录。选中两次训练，按同一轮次对比指标，点击数值就能看到它在原始 CSV 中的位置。

![研流工作台对比两份合成样例在第 74 轮的 mAP50-95](docs/assets/workbench.png)

## 从一条曲线核对一个数字

打开[交互示例](https://jiulics.github.io/ResearchFlow/)，选择 **Augment** 和 **mAP50-95**。在第 74 轮，曲线上的 `0.7030` 对应 [results.csv 的第 75 行](examples/augment/results.csv#L75)。点击「查看来源」就能核对第 2 列、原始文本和文件哈希。

本地工作台可以把这个过程用在自己的实验上。

- **记录实验**　导入训练日志，把数据集、训练种子与评估设置保存在同一条记录中。
- **对比指标**　切换共同指标，按 epoch 对齐曲线，区分零值、缺失值和未记录轮次。
- **导出结果**　将选中的指标导出为 CSV，每行保留实验信息、来源行列与 SHA-256。

## 在 Windows 上启动

准备 Git、Node.js、uv 和 WebView2，在 PowerShell 中运行以下命令。

```powershell
git clone https://github.com/jiulics/ResearchFlow.git
cd ResearchFlow
.\start.cmd
```

下次启动双击 `start.cmd` 即可。也可以[在本机浏览器中运行](docs/guides/quickstart.md#在浏览器中运行)。

## 项目结构

| 目录 | 用途 |
| --- | --- |
| [apps/site](apps/site) | 产品网站和交互演示 |
| [apps/web](apps/web) | Vue 3、TypeScript、ECharts 实验工作台 |
| [apps/api](apps/api) | FastAPI 服务、CSV 解析和 SQLite 存储 |
| [apps/desktop](apps/desktop) | Windows 窗口与本机服务生命周期 |
| [examples](examples) | Augment 与 Baseline 两份合成日志 |
| [tests/browser](tests/browser) | 展示页和工作台的 Playwright 测试 |
| [scripts](scripts) | 构建与工程检查 |
| [docs](docs) | 使用指南、产品路线与工程文档 |

[产品路线](docs/product/roadmap.md) · [接口契约](docs/engineering/api.md) · [持续集成](https://github.com/jiulics/ResearchFlow/actions/workflows/check.yml)
