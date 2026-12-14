# Windows 桌面版构建与验收

## 运行环境

面向 Windows 10 / 11 x64。安装器按当前用户安装，附带 Python 服务、前端资源和所需运行库。使用安装版无需另装 Node.js、Python 或 Rust。首次安装时如果缺少 Microsoft Edge WebView2 Runtime，安装器会联网下载引导程序。离线设备须先准备 [WebView2 运行时](https://developer.microsoft.com/microsoft-edge/webview2/)。

- 从开始菜单打开 ResearchFlow。默认数据库位于 `%LOCALAPPDATA%\ResearchFlow\researchflow.sqlite3`。可用 `RESEARCHFLOW_DB` 指定另一份数据库的绝对路径。迁移数据前请关闭工作台，备份整个数据目录。
- 在安装目录运行 `.\researchflow.exe --temporary` 可开临时库。该模式只隔离数据库及其相邻文件，使用联网服务或系统凭据时仍需自行确认。
- [浏览器收藏](../browser.md) 按需启用。安装器不会自动注册扩展，卸载前请先取消已启用的注册。
- 当前构建没有代码签名。请从可信发布渠道取得安装包，根据同一版本的校验文件检查 SHA-256。散列值只能校验文件内容，不能认证发布者。

## 从源码构建

在 Windows x64 准备 Git、Node.js 24 和 npm、uv、Rust stable 的 `x86_64-pc-windows-msvc` 工具链，以及 Visual Studio 2022 Build Tools 的「使用 C++ 的桌面开发」和 Windows SDK。构建会下载锁定依赖、uv 管理的 Python 3.13 和 Tauri 所需的 NSIS 工具。详见 [Tauri Windows 安装包文档](https://v2.tauri.app/distribute/windows-installer/)。

在仓库根目录打开 PowerShell。单独指定构建环境，避免打包过程调整日常开发虚拟环境。

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $PWD '.local\winbuild'
npm --prefix apps/web ci
npm --prefix apps/web run build
npm --prefix apps/desktop ci
uv run --managed-python --python 3.13 --project apps/api --locked --no-dev --group package scripts/build_windows.py
```

默认流程构建并检查 Python 服务，执行 Rust 单元测试，生成 NSIS 安装包并对构建目录中的真实桌面程序执行隐藏窗口测试。通过后将安装包和校验文件写到根目录 `dist/`。需要更新界面时先重新构建 `apps/web`。仅验证冻结服务时，在最后一条命令后追加 `--sidecar-only`，可跳过 Rust 和 NSIS。

## 随包许可与声明

完整构建把声明放到安装目录 `_internal/ResearchFlow-notices/`，同时输出同内容的 `dist/ResearchFlow_<版本>_notices.zip`。版本来自 `apps/desktop/src-tauri/tauri.conf.json`。启用签名更新时压缩包写入 `dist/signed/`。仅构建服务的 `--sidecar-only` 跳过此步骤。

- `LICENSE`、`NOTICE` 和 `THIRD_PARTY_NOTICES.md` 来自项目根目录。`SOURCES.md` 列出补充原文和对应上游版本。
- 用电子表格打开 `COMPONENTS.tsv` 查看各组件的版本、声明及原文路径。相同内容在 `texts/` 中按 SHA-256 只保存一份。`manifest.json` 保留原文件名与摘要，方便自动核验。
- 发布前检查 `MISSING.tsv` 中缺少许可标签或文本的运行组件及资产。OCR 的两个数据来源包各自声明 MIT，均未附独立 MIT 文本。此情况记录在 `SOURCES.md` 和 `manifest.json` 的 `asset.build_source` 中。

Python 组件由本次 PyInstaller 分析记录映射至打包环境的 wheel，并附 CPython 声明。前端按工作台锁文件收录已安装的生产依赖及 PDF.js 字体、字符映射和 WASM 声明，可能含构建优化时移除的模块。Rust 依据 Windows x64 目标与所选功能遍历 Cargo 普通依赖，附标准库声明。构建使用随依赖分发的文本和已核对版本的本地补充文件，无需在线抓取许可。

### OCR 数据核对

用 `npm ci` 安装完整的工作台构建依赖。构建阶段从 `@tesseract.js-data/chi_sim` 和 `@tesseract.js-data/eng` 1.0.0 各复制一份 `4.0.0_best_int` 语言数据。两个来源包归入 `devDependencies`，Vite 检查模块依赖图，发现它们的包装代码进入应用时会中止构建。阅读器通过本地地址加载语言文件，OCR 引擎仍列为运行时依赖。

声明生成时会比对来源包元数据、源文件、打包后的两份语言数据和上游许可原文。Tauri 构建完成及 NSIS 安装验收时再次核对实际语言文件、清单和许可文本。更换数据或来源包时，先按[补充来源](../../scripts/notices/upstream/SOURCES.md)核对固定版本与许可，再更新 `scripts/notices/ocr.py` 和来源记录。

## 安装验收

**仅在干净的 Windows 测试机或一次性 CI 运行器中执行以下命令。** 它会改动当前用户的安装登记和快捷方式。若已有安装，请使用独立测试环境。完成上述前端构建和依赖安装后，用以下命令替换最后一步。

```powershell
uv run --managed-python --python 3.13 --project apps/api --locked --no-dev --group package scripts/build_windows.py --test-install
```

[Windows installer 工作流](../../.github/workflows/windows.yml) 执行这套检查，成功后归档 `ResearchFlow-Windows-x64`。获取产物后，在包含安装包及校验文件的目录中进行比对。

```powershell
Get-ChildItem -Filter '*-setup.exe' | ForEach-Object {
  $expected = (Get-Content -LiteralPath "$($_.FullName).sha256" -Raw).Split(' ')[0]
  if ((Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash -ne $expected) {
    throw "SHA-256 mismatch for $($_.Name)"
  }
  Write-Output "SHA-256 OK  $($_.Name)"
}
```

1. **服务**。PyInstaller 将工作台静态文件和 Python 模块打入 `researchflow-service.exe` 及同级 `_internal` 目录。验证临时库为空、缺少或伪造会话的 API 请求得到 403、正确会话能查询，父进程关管道后服务退出并释放端口。
2. **窗口**。Tauri 启动子进程，通过匿名管道接收随机端口和一次性会话值。WebView2 仅向本次会话同源的 `/api/` 请求附加凭据。隐藏窗口测试会加载两份合成实验，验证第 74 轮数值、CSV 第 75 行和 SHA-256 格式，退出时等待服务回收。
3. **安装、修复及卸载**　`--test-install` 追加静默安装，在临时库中写入合成项目。移除测试安装目录中的静态入口文件后，用同一安装包进行修复。复查入口、项目和窗口。卸载后检查两个程序已移除且临时数据库仍在，最后清理测试目录。

托管 Windows 工作流还会运行四组独立检查。

- 通过冻结后的服务创建临时示例，打开 PDF、读取译文并导出带图表的 Word 文件。退出示例后核对个人库的记录数量。
- 启用 `RF_VERIFY_INSTALLED_WEBVIEW=1`，通过 Windows UI Automation 操作安装后的实际窗口。修复后换用新的 WebView2 资料目录重开同一工作库，直接核对原有实验、CSV 文本与哈希。
- 在临时浏览器配置中加载 Chromium 和 Edge 扩展，完成注册、投递、重复收藏与注销。
- 分别从 0.2.0、0.3.0 和 0.4.0 直接升级到 `tauri.conf.json` 指定的版本。每个旧安装包都须符合[固定的 SHA-256](../../scripts/windows_upgrade_packages.py)，新安装包须通过同名校验文件的检查。每条路径使用独立临时目录，先写入合成项目、论文和笔记。升级后在同一用户资料目录打开正常窗口，导入两次合成实验并查看原始记录。关窗后重启服务，逐项比对项目关联、题录、笔记和实验名称。

从 0.4.0 升级时，脚本还会通过旧版阅读器接口上传一页空白 PDF，并写入含中英文、数字和单位的 OCR 校订文字。升级完成后及关窗重开服务后各读回一次，核对原文件字节、SHA-256、版本编号、校订正文、OCR 状态和修订摘要。空白页无法重新提取出校订文字，因此能发现缓存丢失。此项测试无须配置模型。

### 安装后的示例项目

仅 GitHub 托管的独立安装验收会在首次载入两份 CSV 后、同版修复前，再打开一次正常窗口。这个步骤复用刚才的合成个人库，使用新的 WebView2 资料目录。升级和修复后的重开沿用各自原有检查。

1. 从「工作台」选择「体验完整项目 → 打开临时工作区 → 从论文开始」。Windows UI Automation 在本次窗口的无障碍树中检查第 1 页 PDF 的渲染标记、画面尺寸、评估条件原文和段落校订入口，再切换到「阅读笔记 → 预览」，核对中文对照与复现笔记。
2. 进入「实验对比」，核对 Augment 和 Baseline 的第 74 轮数值。沿示例进度条进入「科研绘图」，检查已保存的第 1 版原图，点击「打开此版本」，核对曲线预览区域、960 × 450 像素及两条末轮读数。
3. 打开「核对差值」，检查第 100 轮的 0.7264、0.6098 和差值 0.1166。进入「导出报告 → 预览」，核对章节、表头、数值和有可见尺寸的插图。窗口测试止于预览，不调用系统文件保存对话框。Word 和 PDF 文件内容由冻结服务验收另行检查。
4. 通过正常关闭窗口结束示例。等待服务退出，检查临时目录已清理，再以只读方式逐行比较个人库内的实验、全部轮次和元数据，并核对项目、论文、阅读进度、文稿、图表等十张业务表仍为空。

无障碍检查验证控件、内容和显示区域，不逐像素判断画质。脚本的离线单测使用模拟节点与合成 SQLite 库，单测结果不能代替托管安装验收。

### 独立运行环境

安装、同版修复和跨版本升级均在仓库外的临时目录进行，安装路径和用户资料路径都含中文与空格。已安装的服务、隐藏窗口和正常窗口各自在空工作目录启动，仅继承必要的 Windows 系统变量。应用的 `PATH` 仅包含 `System32`。测试检查 Python、Node、Git、uv 和 Rust 等开发命令未出现在这条搜索路径中。应用不继承构建工具、仓库或 CI 配置，也不设置 `RESEARCHFLOW_DB`、`RESEARCHFLOW_WEB_DIR`。服务须在临时用户的默认 `%LOCALAPPDATA%\ResearchFlow\researchflow.sqlite3` 创建并重开数据库。

正常窗口验收按窗口 PID 查找同目录的服务子进程，确认服务从随包的 `_internal` 加载 Python 运行库，并通过 [Get-NetTCPConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/get-nettcpconnection) 核对监听地址及端口归属。验收时还检查两个进程的直接子进程，并在关窗后等待原服务进程退出。每次启动都指定新的 [WebView2 用户数据目录](https://learn.microsoft.com/en-us/microsoft-edge/webview2/reference/win32/webview2-idl?view=webview2-1.0.4258.31)，正常窗口须实际写入该目录。

这套检查模拟普通用户启动已安装软件时的进程环境。托管运行器仍装有构建工具，测试控制端需要 Python 和 PowerShell。测试沿用运行器的 Windows 账户、权限、系统 WebView2 和安装登记。Tauri 通过 Windows 已知文件夹接口定位应用目录，仍可能在运行器账户的本地应用数据目录中创建目录。进程检查只覆盖验收时刻。全新系统、受限账户、组织策略和安全软件兼容性须另行验证。

如需在已有安装目录手动复测临时会话，可执行以下命令，退出码 0 表示成功。

```powershell
$test = Start-Process -FilePath '.\researchflow.exe' -ArgumentList '--smoke-test' -WindowStyle Hidden -Wait -PassThru
$test.ExitCode
```

## 保留的源码入口

仓库根目录的 `.\start.cmd` 可用 Node.js、npm 与 uv 启动原有 pywebview 窗口。浏览器调试与 Playwright 仍走 `apps/desktop/launch.py --serve --temporary`，仅绑定本机，未采用 Tauri 私有会话机制。请勿将调试端口对外转发。单文件预览版与浏览器调试详见[开发与验收](development.md)。

## 版本检查和签名更新

**默认构建**。打开「设置 → 版本与更新」只读取本地版本。点击「检查更新」后才会请求 [GitHub 最新正式版接口](https://docs.github.com/en/rest/releases/releases#get-the-latest-release)。将发布页网址复制到浏览器，手动下载 Windows x64 安装包。如果 GitHub 给出了文件摘要，可在设置中选择本地安装包计算并比对 SHA-256。工作台不会上传或执行选中的文件。没有摘要或文件超过 512 MiB 时，使用上文的 PowerShell 命令比对。摘要不一致时请勿安装。

**可选签名构建**。仅对明确指定 `--signed-updates`、同时提供配套签名配置的构建开启 Rust 的 `signed-updates` 功能。更新器使用 [Tauri 的更新签名机制](https://v2.tauri.app/plugin/updater/)，与 Windows Authenticode 分开。缺失密钥时默认构建照常运行，显式请求签名时会在打包前终止，避免误发未签名的更新。

<!-- prettier-ignore -->
| CI 环境变量 | 用途 |
| --- | --- |
| `RESEARCHFLOW_UPDATER_PUBLIC_KEY` | Tauri 公钥文件中的完整单行文本。构建时写入更新器配置，不能填文件路径。 |
| `TAURI_SIGNING_PRIVATE_KEY` | 由受保护的发布任务注入 Tauri 私钥内容或受控临时路径。 |
| `TAURI_SIGNING_PRIVATE_KEY_PASSWORD` | 私钥口令，按密钥设置提供。 |

仅在受信任的发布任务中传入密钥，禁止向拉取请求提供。当前普通 CI 不依赖上述配置。若要单独测试可选代码的编译，在生成 sidecar 后运行第一条命令即可，不需要私钥。第二条命令仅用于已配置签名的干净 Windows 发布运行器。

```powershell
cargo test --release --locked --features signed-updates --manifest-path apps/desktop/src-tauri/Cargo.toml
uv run --managed-python --python 3.13 --project apps/api --locked --no-dev --group package scripts/build_windows.py --test-install --signed-updates
```

将 `dist/signed/` 中同一次构建的 `*-setup.exe`、`*.exe.sha256`、`*.exe.sig`、`*_notices.zip` 和 `latest.json` 一起附到对应的 GitHub Release。使用 `v主版本.次版本.补丁` 标签，版本和文件名须与生成的清单完全一致。只在签名和安装验收成功后发布这些文件。签名渠道依赖最新正式版的 `latest.json`，发布不带清单的正式版会使该渠道不可用。

**签名版用户**。先保存工作并关闭工作台，在安装目录运行 `.\researchflow.exe --check-update`。该入口独立运行，不启动本地数据库服务。发现新版本会要求确认，默认选择取消。确认后仅接受本仓库对应版本的 Windows x64 安装包，Tauri 验证签名和签名绑定的版本号，通过后启动安装。安装完成后手动重开工作台。普通版本使用「设置」内的手动检查入口。
