# 开发与验收

可选的[本机模型验收](model-evaluation.md)使用合成论文和实验记录，验证跨论文问答、数字溯源、公式保护与双语 PDF。

以下命令在仓库根目录执行。运行时依赖和测试工具分别锁定在 apps/api/uv.lock、apps/web/package-lock.json、tests/browser/package-lock.json 中。

## 代码组织

按功能和数据流组织模块。页面负责组合组件，交互状态放在 composables，网络请求集中在 api，独立计算放在 utils。后端路由处理参数与响应，解析、存储和导出由各自模块完成。

一个函数完成一项可命名的操作。优先抽取重复逻辑，让输入、返回值和副作用清晰可见。单文件以 200 行为参考，需要完整保留的组件、页面结构或算法可以适当超过。持续集成会列出较长文件，供评审时检查职责与函数边界。

前端使用 TypeScript 严格模式、ESLint 和 Prettier，Python 使用 Ruff 做格式、导入顺序与圈复杂度检查。修改导入或溯源逻辑时，补充能从原文件核对预期值的回归测试。

## 分别启动服务

第一步在一个终端运行 API。开发时建议用 RESEARCHFLOW_DB 指向独立的绝对路径。默认路径与正式工作台共用。

```sh
uv run --directory apps/api --locked uvicorn researchflow.main:app --host 127.0.0.1 --port 8765
```

在另一个终端运行前端，打开 Vite 提示的本机网址。Vite 将 /api 转发到 127.0.0.1:8765，保留原请求的 Host。工作台仅供可信的单用户本机使用，没有账号系统。

```sh
npm --prefix apps/web ci
npm --prefix apps/web run dev
```

## 构建与自动测试

```sh
uv run --project apps/api --locked python scripts/source_report.py
uv run --project apps/api --locked ruff check --extend-select C901,I apps/api/researchflow apps/api/tests apps/desktop scripts
uv run --project apps/api --locked ruff format --check apps/api/researchflow apps/api/tests apps/desktop scripts
uv run --project apps/api --locked pytest apps/api/tests -q
npm --prefix apps/web ci
npm --prefix apps/web run format:check
npm --prefix apps/web run lint
npm --prefix apps/web test
node --test apps/extension/tests/*.test.mjs
npm --prefix apps/web run build
npm --prefix tests/browser ci
npm --prefix tests/browser exec -- playwright install chromium
npm --prefix tests/browser run test:site
npm --prefix tests/browser run test:app
```

展示页测试使用 18622 端口，检查五种屏幕宽度、语言切换、文献与实验关联、原始 CSV、SHA-256、演示视频和字幕。工作台测试使用 18623 端口和临时数据库，覆盖文献分类、PDF 批注、真实离线 OCR、实验溯源、翻译与报告导出。模型测试使用本机模拟接口。

[桌面会话测试](../../tests/browser/workbench/desktop.spec.js)另启临时 Python 服务，复用 Tauri 的会话脚本，检查会话校验和页面资源策略下的 PDF 导入、渲染与扫描页识别。测试完成后通过标准输入管道通知服务退出。

手动试用临时库可运行以下命令。浏览器视图偏好按地址与端口保存，实验快照写入 SQLite。换端口不会迁移浏览器视图，默认显示最近两次实验。

```sh
uv run --project apps/api --locked apps/desktop/launch.py --serve --temporary --port 8765
```

### 跨工作库验收

完成前端构建并为 `tests/browser` 安装 Chromium 后，在仓库根目录执行以下命令。

```sh
uv run --project apps/api --locked python tests/integration/workspace_journey.py
```

[验收脚本](../../tests/integration/workspace_journey.py)用两个独立的临时工作库，先后启动四次本机服务与全新的 Chromium 会话。检查历史报告、笔记选区、旧版 PDF 批注、图表、原始 CSV 及下载摘要。目标库先恢复输入的备份，再回退到原项目，最后重新恢复迁入的内容。工作库和样本均由测试创建。

### 浏览器扩展打包

`python scripts/package_extension.py` 将运行文件、LICENSE 和 NOTICE 写入 `dist/` 下与桌面版同版本的 ZIP。Windows 工作流会解压同一份 ZIP，在隔离的浏览器配置中验证本机消息投递与去重。

## Windows 独立安装版

参阅 [Tauri 2 和 Windows 安装验收](desktop.md)。工作流构建 Python 本地服务、验证窗口和进程生命周期，随后检查 NSIS 安装、同版本重装和卸载。仓库使用 Rustfmt 和 Clippy，签名更新单独编译测试。

提交按功能分组，常用前缀为 `feat`、`fix`、`refactor`、`test`、`docs`。迁移变更增加旧库升级与回退用例，计算变更同时检查零值和缺失值。公开仓库只使用合成样例。

## 旧版单文件预览构建

先完成前端构建。建议用 uv 管理的独立 CPython 环境，避免 Conda 环境中的本地动态库影响打包。以下命令在 PowerShell 中运行。

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path (Get-Location) ".local\winvenv"
uv run --managed-python --python 3.13 --project apps/api --locked --no-dev --extra desktop --group package scripts/package_windows.py
Remove-Item Env:UV_PROJECT_ENVIRONMENT
```

打包脚本固定一份前端构建，使用 PyInstaller 生成单文件程序，在临时数据库中打开隐藏的 WebView2 窗口，载入两份合成日志，核对数值和第 75 行。通过后写入 `dist/ResearchFlow.exe` 和 `dist/ResearchFlow.exe.sha256`。程序依赖系统的 WebView2 运行时。

## 从内置项目生成展示材料

执行 `uv run --project apps/api --locked scripts/export_example.py`，使用临时工作库导出 `dist/ResearchFlow-example.pdf` 和 `dist/ResearchFlow-example.docx`。脚本按公开 CSV 的 SHA-256 校验两份报告中的来源，检查曲线、关键数值和 Word 原生表格。字体与文件创建时间会影响导出文件的二进制摘要。

在工作台构建和浏览器测试依赖准备好后，进入 `tests/browser` 执行 `npx playwright test --config=showcase/playwright.config.js`。脚本会打开临时示例项目，按引导生成双语阅读、实验对比和报告预览三张截图。检查 `test-results/showcase/` 中的图片后，按文件名更新 `apps/site/assets/workbench/`。

## 同步版本号

在仓库根目录运行 `python scripts/release_version.py`，核对服务、网页、桌面端和扩展的版本及锁文件。准备新版本时运行 `python scripts/release_version.py --set 0.5.0`，把示例版本替换为目标版本。脚本先核对当前各处版本一致，再更新本地项目字段。发布记录和旧版升级基线保留原版本。提交前用 `git diff` 复核，公开下载地址待发布附件验证通过再切换。

## 更新公开站点

在本机预览，不需要构建前端。

```sh
uv run --no-project python -m http.server 8060 --bind 127.0.0.1 --directory apps/site
```

GitHub Pages 只读取 gh-pages 分支根目录。发布者确认站点测试通过、变更已提交到 main 后，执行 `git subtree push --prefix=apps/site origin gh-pages`。此命令只推送站点子目录。请勿把应用数据库、真实日志、打包输出或用户配置放到该目录。
