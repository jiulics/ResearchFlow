# 在 Chrome 或 Edge 中收藏文献

扩展读取你主动打开的当前网页。发送前可以修改题名、作者、期刊或会议、年份、DOI、arXiv 编号、网址和摘要。只有点击「确认发送到本机收件箱」才会提交表单。这一步不会下载论文全文。

## 安装和连接

1. 安装带有 `researchflow-service.exe` 的研流 Windows 桌面版。旧版单文件预览程序与 `start.cmd` 不包含已注册的浏览器收件程序。
2. 在 Chrome 打开 `chrome://extensions`，或在 Edge 打开 `edge://extensions`。开启开发者模式，选择「加载已解压的扩展程序」，指向解压的 [ResearchFlow-extension-0.2.0.zip](https://github.com/jiulics/ResearchFlow/releases/download/v0.2.0/ResearchFlow-extension-0.2.0.zip) 中含有 `manifest.json` 的目录。源码用户也可以选择 [apps/extension](../apps/extension)。
3. 点击研流扩展，展开「连接浏览器与研流」。在含 `researchflow-service.exe` 和 `_internal` 的安装目录打开 PowerShell，执行弹窗里带有实际扩展 ID 的命令。下面的占位符需要替换。

```powershell
.\researchflow-service.exe --register-browser <扩展ID>
```

程序使用当前用户的 Chrome 和 Edge 原生消息注册项，无需管理员权限。每次注册会替换允许的扩展列表。若两个浏览器的扩展 ID 不同，请在同一条命令中依次提供两个 ID。移动解压目录、重装扩展或更换程序路径后，重新核对 ID 并注册。

## 收藏和导入

1. 在论文详情页点击研流图标。检查作者顺序、预印本版本号及摘要。网页没有提供对应字段时可以手工补充。为减少敏感信息，预填网址会去掉用户名、密码、查询参数和片段。若文章依赖查询参数才能定位，请手工填入可分享的完整链接。
2. 确认后，浏览器通过 `org.researchflow.capture` 把当前表单发往本机。此时可以不启动研流。
3. 打开研流文献中心，选择收件箱中的「同步扩展收藏」。系统按 DOI、arXiv 标识及已有版本信息查重。未提供这些标识时优先匹配来源网址。重复条目不覆盖已有笔记。
4. 已入库和已识别的重复条目会从队列移除。失败条目保留在本地，可检查内容后再次导入。被删除的论文需要先从回收站恢复。

收件目录默认为 `%LOCALAPPDATA%\ResearchFlow\inbox`，临时文件写完后才会改名为 JSON。收件内容与数据库均以明文保存在本机。若自定义 `RESEARCHFLOW_DB`，浏览器启动环境与研流必须使用同一数据库绝对路径，收件目录位于该文件同级。单条原生消息上限为 256 KiB。

## 断开连接

卸载前在安装目录执行下列命令，再从浏览器扩展管理页移除扩展。注销不会删除已收藏的论文和待导入记录。

```powershell
.\researchflow-service.exe --unregister-browser
```

如连接失败，请核对扩展 ID、安装路径和当前用户。若浏览器禁止在某些内部页面注入脚本，可改在论文公开详情页操作。权限及消息格式参见 [Chrome 原生消息](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging) 和 [Edge 原生消息](https://learn.microsoft.com/en-us/microsoft-edge/extensions/developer-guide/native-messaging)。
