# 开发与验收

以下命令在仓库根目录执行。运行时依赖和测试工具分别锁定在 apps/api/uv.lock、apps/web/package-lock.json、tests/browser/package-lock.json 中。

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
uv run --project apps/api --locked ruff check apps/api/researchflow apps/api/tests apps/desktop
uv run --project apps/api --locked pytest apps/api/tests -q
npm --prefix apps/web ci
npm --prefix apps/web run build
npm --prefix tests/browser ci
npm --prefix tests/browser exec -- playwright install chromium
npm --prefix tests/browser run test:site
npm --prefix tests/browser run test:app
```

展示页测试启动 18622 端口，检查五个宽度、实验切换、原始 CSV 与 SHA-256。工作台测试使用 18623 端口和临时数据库，覆盖导入错误、切换指标、点击曲线、刷新、两份来源、200 行导出、缺失和删除。运行结束后服务退出。

手动试用临时库可运行以下命令。浏览器视图偏好按地址与端口保存，实验快照写入 SQLite。换端口不会迁移浏览器视图，默认显示最近两次实验。

```sh
uv run --project apps/api --locked apps/desktop/launch.py --serve --temporary --port 8765
```

## Windows 单文件预览版

先完成前端构建。建议用 uv 管理的独立 CPython 环境，避免 Conda 环境中的本地动态库影响打包。以下命令在 PowerShell 中运行。

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path (Get-Location) ".local\winvenv"
uv run --managed-python --python 3.13 --project apps/api --locked --no-dev --extra desktop --group package apps/desktop/package_windows.py
Remove-Item Env:UV_PROJECT_ENVIRONMENT
```

打包脚本固定一份前端构建，使用 PyInstaller 生成单文件程序，在临时数据库中打开隐藏的 WebView2 窗口，载入两份合成日志，核对数值和第 75 行。通过后写入 `dist/ResearchFlow.exe` 和 `dist/ResearchFlow.exe.sha256`。程序依赖系统的 WebView2 运行时。生成物仅用于本机预览，未做代码签名、安装包和自动升级。

## 更新公开站点

在本机预览，不需要构建前端。

```sh
uv run --no-project python -m http.server 8060 --bind 127.0.0.1 --directory apps/site
```

GitHub Pages 只读取 gh-pages 分支根目录。发布者确认站点测试通过、变更已提交到 main 后，执行 `git subtree push --prefix=apps/site origin gh-pages`。此命令只推送站点子目录。请勿把应用数据库、真实日志、打包输出或用户配置放到该目录。
