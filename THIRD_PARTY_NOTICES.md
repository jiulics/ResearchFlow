# 第三方组件与资源

研流的原创基础版代码采用 [Apache License 2.0](LICENSE)。各依赖、随附资源和工具沿用各自的授权条款。本文件列出主要来源，便于核对构建时实际选用的版本。

| 范围 | 主要项目与资源 | 版本依据 |
| --- | --- | --- |
| Windows 桌面 | [Tauri](https://github.com/tauri-apps/tauri)、WebView2 接口、Windows 系统接口 | [Cargo.lock](apps/desktop/src-tauri/Cargo.lock) |
| 工作台 | [Vue](https://github.com/vuejs/core)、Pinia、Vue Router、[Lucide](https://lucide.dev/)、[Apache ECharts](https://echarts.apache.org/)、KaTeX、Marked、DOMPurify | [package-lock.json](apps/web/package-lock.json) |
| 阅读与识别 | [PDF.js](https://github.com/mozilla/pdf.js) 字体、字符映射、色彩配置和 WASM 模块，[Tesseract.js](https://github.com/naptha/tesseract.js) 与中英文识别资源 | [资源准备脚本](apps/web/scripts/runtimeAssets.ts) |
| 本机服务 | [CPython](https://www.python.org/)、FastAPI、SQLAlchemy、Alembic、AsyncSSH、NumPy、Matplotlib、pypdf、ReportLab、python-docx 等 | [uv.lock](apps/api/uv.lock) |
| 打包工具 | [PyInstaller](https://pyinstaller.org/)、NSIS、Vite | [构建入口](scripts/build_windows.py) |

## 产品演示

产品演示中的论文和训练日志为合成示例。旁白采用 [Kokoro-82M v1.1 中文语音模型](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh) 和 [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 在本地生成。配乐为本项目合成，视频使用 FFmpeg 编码。演示用的语音模型与编码工具未包含在工作台中。

## 软件包中的声明

Windows 构建会从安装的依赖中收集许可文本和声明。随包目录为 `_internal/ResearchFlow-notices`。清单按软件生态、包名和版本组织。安装环境中没有附带独立文本的条目会单独列出，方便核对上游发行材料。PDF.js 和 OCR 的部分声明也位于程序自带的 `_internal/web/vendor` 中。
