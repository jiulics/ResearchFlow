# Output vocabulary is closed. Never print a UIA name, URL, form value, path or exception message.
function Get-ResearchFlowExampleDiagnostic($View) {
    $surface = $View.Surface
    $labels = [ordered]@{
        'guide' = '选择要体验的环节'
        'reader' = '论文阅读'
        'paper-title' = 'OrchardDetection:AnAugmentationStudy'
        'version' = 'PDF#1'
        'loading-PDF' = '正在打开PDF'
        'toolbar' = '对照翻译'
        'PDF-page-1' = 'PDF第1页'
        'parallel-page-1' = 'PDF#1·第1页'
        'source-sentence' = 'Bothrunsusethesamevalidationsplit'
        'translation-editor' = '校订第'
        'note' = '对照实验前先核对哪些条件'
        'editor' = 'Markdown正文'
        'chart' = '训练曲线'
        'versions' = '保存与版本'
        'plot' = '查看图表来源'
        'analysis' = '最终轮差值'
        'report' = '果园目标检测·实验简报'
        'figure' = '图1验证集指标随训练轮次的变化'
        'return' = '返回目录'
    }
    $hints = [ordered]@{
        'expired' = '示例已结束|示例已过期'
        'missing-PDF' = '请在文献中心添加PDF|未找到.*?PDF|MissingPDFException'
        'invalid-PDF' = 'InvalidPDF|InvalidorcorruptedPDF|无法打开此PDF|无法读取PDF'
        'API-denied' = '会话无效|会话已失效|访问被拒绝|403Forbidden'
        'local-service' = '无法连接本地服务|本地服务返回错误'
        'network' = 'Failedtofetch|NetworkError|Loadfailed'
        'worker' = 'fakeworker|WorkerMessageHandler|Failedtoconstruct.?(Shared)?Worker|pdf\.worker'
        'module-import' = 'dynamicallyimportedmodule|modulespecifier|Failedtoloadmodulescript'
        'unexpected-token' = 'Unexpectedtoken|Unexpectedidentifier|SyntaxError'
        'API-error' = 'API错误|接口请求失败|请求失败|HTTP[45][0-9]{2}|文献版本不存在|未找到文献'
        'MIME' = 'MIMEtype'
        'CSP' = 'ContentSecurityPolicy|violatesthefollowing|blockedbyCSP'
        'wrong-worker-version' = 'doesnotmatchtheWorkerversion'
        'missing-feature' = 'isnotafunction|isnotdefined|isnotaconstructor|notimplemented'
        'missing-Promise.withResolvers' = 'Promise\.withResolvers'
        'missing-URL.parse' = 'URL\.parse'
        'missing-Uint8Array' = 'Uint8Array\.(fromBase64|toBase64|fromHex)'
        'missing-structuredClone' = 'structuredClone'
        'canvas' = 'OffscreenCanvas|CanvasRenderingContext|canvas.*?failed'
        'render' = '渲染失败|PDF加载失败|PDF打开失败|加载PDF失败|PDF渲染错误'
        'range' = 'Invalidarraylength|Invalidtypedarraylength|Maximumcallstack'
        'password' = 'PasswordException|passwordrequired'
    }
    $shown = @($labels.Keys | Where-Object { $surface.Contains($labels[$_]) })
    $errors = @($hints.Keys | Where-Object { $surface -match $hints[$_] })
    $step = 'unknown'
    if ($surface -match '临时示例([1-6])/6') { $step = $Matches[1] }
    $links = @('从论文开始', '阅读笔记', '实验对比', '科研绘图', '核对差值', '导出报告', '返回目录')
    $anchors = @()
    foreach ($link in $links) {
        $count = @($View.Actions | Where-Object { $_.Kind -eq 'Link' -and $_.Visible -and $_.Label -eq $link }).Count
        if ($count) { $anchors += "$link=$count" }
    }
    return "example step=$step, visible=[$($shown -join ',')], links=[$($anchors -join ',')], known-errors=[$($errors -join ',')]"
}
